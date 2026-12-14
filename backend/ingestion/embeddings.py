import os
from collections.abc import Sequence

import torch
from sentence_transformers import SentenceTransformer

MODEL_NAME = "all-MiniLM-L6-v2"
EMBEDDING_DIMENSION = 384
BATCH_SIZE = 32

torch.set_num_threads(max(1, int(os.getenv("EMBEDDING_NUM_THREADS", "1"))))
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