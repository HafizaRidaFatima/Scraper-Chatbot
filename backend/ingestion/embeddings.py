from collections.abc import Sequence

from sentence_transformers import SentenceTransformer

MODEL_NAME = "all-MiniLM-L6-v2"
EMBEDDING_DIMENSION = 384
BATCH_SIZE = 32

_MODEL = SentenceTransformer(MODEL_NAME)


def embed(texts: Sequence[str]) -> list[list[float]]:
    if not texts:
        return []

    vectors = _MODEL.encode(
        list(texts),
        batch_size=BATCH_SIZE,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )
    return vectors.tolist()