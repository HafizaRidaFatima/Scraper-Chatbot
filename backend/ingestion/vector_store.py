import logging
import time
from collections.abc import Sequence

from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from backend.database.models import Message
from backend.ingestion.embeddings import EMBEDDING_DIMENSION, embed

logger = logging.getLogger(__name__)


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


def search(db: Session, site_id: int, query: str, k: int) -> list[Message]:
    if k < 1:
        raise ValueError("k must be at least 1")

    started_at = time.perf_counter()
    query_embedding = embed([query])[0]
    if len(query_embedding) != EMBEDDING_DIMENSION:
        raise ValueError("The embedding model returned a vector with an unexpected dimension")
    embedded_at = time.perf_counter()

    results = (
        db.query(Message)
        .filter(Message.site_id == site_id)
        .order_by(Message.embedding.cosine_distance(query_embedding))
        .limit(k)
        .all()
    )
    finished_at = time.perf_counter()
    logger.info(
        "Vector search timings for site %s: embedding=%.2fs database=%.2fs",
        site_id,
        embedded_at - started_at,
        finished_at - embedded_at,
    )
    return results