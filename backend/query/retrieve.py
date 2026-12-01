import re

from sqlalchemy.orm import Session

from backend.database.models import Message
from backend.ingestion.vector_store import search

TOP_K = 20
MAX_OVERVIEW_CHUNKS = 12  # hard cap so overview questions can't burn the daily token quota

_OVERVIEW_PATTERNS = (
    r"\b(?:every|all)\s+(?:the\s+)?(?:data|information|content|details)\b",
    r"\b(?:entire|whole)\s+(?:website|site)\b",
    r"\bextract\s+(?:(?:all|these|the)\s+)?(?:specific\s+)?"
    r"(?:data|details|fields)\b",
    r"\b(?:explain|describe|summari[sz]e|overview)\s+"
    r"(?:(?:the|this)\s+)?(?:website|site)\b",
    r"\bwhat\s+(?:is|does)\s+(?:on|this)\s+(?:the\s+)?(?:website|site)\b",
)


def retrieve(db: Session, site_id: int, question: str) -> list[Message]:
    return search(db, site_id, question, k=TOP_K)


def is_site_overview_question(question: str) -> bool:
    normalized_question = question.lower()
    return any(
        re.search(pattern, normalized_question)
        for pattern in _OVERVIEW_PATTERNS
    )


def retrieve_all(db: Session, site_id: int) -> list[Message]:
    chunks = (
        db.query(Message)
        .filter(Message.site_id == site_id)
        .order_by(Message.id.asc())
        .all()
    )
    if len(chunks) <= MAX_OVERVIEW_CHUNKS:
        return chunks

    # Sample evenly so the whole site is still represented
    step = len(chunks) / MAX_OVERVIEW_CHUNKS
    return [chunks[int(i * step)] for i in range(MAX_OVERVIEW_CHUNKS)]