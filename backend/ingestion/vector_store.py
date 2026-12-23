import logging
import re
import time
from collections.abc import Sequence

from sqlalchemy import func
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from backend.database.models import Message
from backend.ingestion.embeddings import EMBEDDING_DIMENSION, embed

logger = logging.getLogger(__name__)

RRF_K = 60
CANDIDATE_MULTIPLIER = 5


def save_chunks(db: Session, site_id: int, chunks: Sequence[str]) -> None:
    chunk_texts = list(chunks)
    if not chunk_texts:
        return

    embeddings = embed(chunk_texts)
    if len(embeddings) != len(chunk_texts) or any(
        len(embedding) != EMBEDDING_DIMENSION for embedding in embeddings
    ):
        raise ValueError("The embedding model returned vectors with an unexpected shape")

    db.bulk_insert_mappings(
        Message,
        [
            {"site_id": site_id, "content": chunk, "embedding": embedding}
            for chunk, embedding in zip(chunk_texts, embeddings)
        ],
    )
    db.commit()


def _keyword_search(
    db: Session,
    site_id: int,
    query: str,
    limit: int,
) -> list[Message]:
    search_vector = func.to_tsvector(
        "simple",
        func.coalesce(Message.content, ""),
    )
    search_query = func.plainto_tsquery("simple", query)
    rank = func.ts_rank_cd(search_vector, search_query)

    results = (
        db.query(Message)
        .filter(
            Message.site_id == site_id,
            search_vector.op("@@")(search_query),
        )
        .order_by(rank.desc())
        .limit(limit)
        .all()
    )

    if not results:
        terms = re.findall(r"\w+", query, flags=re.UNICODE)
        if terms:
            fallback_query = func.plainto_tsquery("simple", terms[0])
            for term in terms[1:]:
                fallback_query = fallback_query.op("||")(
                    func.plainto_tsquery("simple", term)
                )

            fallback_rank = func.ts_rank_cd(search_vector, fallback_query)
            results = (
                db.query(Message)
                .filter(
                    Message.site_id == site_id,
                    search_vector.op("@@")(fallback_query),
                )
                .order_by(fallback_rank.desc())
                .limit(limit)
                .all()
            )

    return results


def _reciprocal_rank_fusion(
    ranked_lists: Sequence[Sequence[Message]],
    limit: int,
) -> list[Message]:
    scores: dict[int, float] = {}
    messages: dict[int, Message] = {}
    for ranked_messages in ranked_lists:
        for rank, message in enumerate(ranked_messages, start=1):
            if message.id is None:
                raise ValueError("Search results must have persisted message IDs")
            messages[message.id] = message
            scores[message.id] = scores.get(message.id, 0.0) + (
                1.0 / (RRF_K + rank)
            )

    return sorted(
        messages.values(),
        key=lambda message: (-scores[message.id], message.id),
    )[:limit]


def search(db: Session, site_id: int, query: str, k: int) -> list[Message]:
    if k < 1:
        raise ValueError("k must be at least 1")

    query = query.strip()
    if not query:
        return []

    started_at = time.perf_counter()
    candidate_limit = max(k * CANDIDATE_MULTIPLIER, 20)
    keyword_results = _keyword_search(
        db,
        site_id,
        query,
        candidate_limit,
    )

    query_embeddings = embed([query])
    if len(query_embeddings) != 1 or len(query_embeddings[0]) != EMBEDDING_DIMENSION:
        raise ValueError("The embedding model returned a vector with an unexpected shape")

    semantic_results = (
        db.query(Message)
        .filter(
            Message.site_id == site_id,
            Message.embedding.isnot(None),
        )
        .order_by(Message.embedding.cosine_distance(query_embeddings[0]))
        .limit(candidate_limit)
        .all()
    )
    results = _reciprocal_rank_fusion(
        (keyword_results, semantic_results),
        k,
    )

    finished_at = time.perf_counter()
    logger.info(
        "Hybrid search for site %s returned %s chunks "
        "(%s keyword, %s semantic) in %.2fs",
        site_id,
        len(results),
        len(keyword_results),
        len(semantic_results),
        finished_at - started_at,
    )
    return results