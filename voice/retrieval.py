import logging
import re
import threading
import time
from collections import OrderedDict

from sqlalchemy.exc import OperationalError

from backend.database.connection import SessionLocal
from backend.query.retrieve import (
    is_site_overview_question,
    is_visual_caption_question,
    retrieve,
    retrieve_all,
)

logger = logging.getLogger(__name__)

MAX_CHARS = 1200

CACHE_TTL = 15 * 60
CACHE_MAX_ITEMS = 500

_cache: "OrderedDict[tuple, tuple[float, str]]" = OrderedDict()
_lock = threading.Lock()


def _normalize(q: str) -> str:
    q = q.lower()
    q = re.sub(r"[^\w\s]", "", q)
    return re.sub(r"\s+", " ", q).strip()


def _search_db(site_id: int, question: str) -> str:
    for attempt in range(2):
        db = SessionLocal()
        try:
            if is_site_overview_question(question):
                chunks = retrieve_all(db, site_id)
            elif is_visual_caption_question(question):
                chunks = retrieve(db, site_id, question)
            else:
                from backend.query.rerank import rerank

                chunks = rerank(
                    question,
                    retrieve(db, site_id, question),
                )
            texts = [
                f"[Chunk {i}] {c.content[:MAX_CHARS]}"
                for i, c in enumerate(chunks, 1)
                if c.content
            ]
            return "\n\n".join(texts)
        except OperationalError:
            db.rollback()
            if attempt == 1:
                raise
            logger.exception(
                "Voice keyword search failed on attempt %s; retrying",
                attempt + 1,
            )
        finally:
            db.close()


def get_voice_context(site_id: int, question: str) -> str:
    key = (site_id, _normalize(question))
    now = time.time()

    with _lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < CACHE_TTL:
            _cache.move_to_end(key)
            return hit[1]

    result = _search_db(site_id, question)

    with _lock:
        _cache[key] = (now, result)
        _cache.move_to_end(key)
        while len(_cache) > CACHE_MAX_ITEMS:
            _cache.popitem(last=False)
    return result


def clear_voice_cache(site_id: int | None = None) -> None:
    with _lock:
        if site_id is None:
            _cache.clear()
        else:
            for k in [k for k in _cache if k[0] == site_id]:
                del _cache[k]