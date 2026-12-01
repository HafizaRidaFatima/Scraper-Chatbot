from collections.abc import Sequence

from sentence_transformers import CrossEncoder

from backend.database.models import Message

MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"
RERANK_BATCH_SIZE = 32
TOP_K = 5

_MODEL = CrossEncoder(MODEL_NAME)


def rerank(question: str, chunks: Sequence[Message]) -> list[Message]:
    if not chunks:
        return []

    pairs: list[tuple[str, str]] = []
    for chunk in chunks:
        content = chunk.content
        if content is None:
            raise ValueError("Chunks must have content to be reranked")
        pairs.append((question, content))

    scores = _MODEL.predict(pairs, batch_size=RERANK_BATCH_SIZE)
    if len(scores) != len(chunks):
        raise RuntimeError("The reranker returned an unexpected number of scores")

    ranked_chunks = sorted(
        zip(scores, chunks),
        key=lambda item: float(item[0]),
        reverse=True,
    )
    return [chunk for _, chunk in ranked_chunks[:TOP_K]]