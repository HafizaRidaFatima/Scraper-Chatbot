from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database.connection import get_db
from backend.database.models import ChatHistory, site as Site, user as User
from backend.schemas.history import MessageOut

router = APIRouter()


@router.get("/history", response_model=list[MessageOut])
def get_history(
    site_id: int | None = Query(default=None, ge=1),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ChatHistory]:
    query = db.query(ChatHistory).filter(ChatHistory.user_id == current_user.id)
    if site_id is not None:
        site_record = (
            db.query(Site)
            .filter(Site.id == site_id, Site.user_id == current_user.id)
            .first()
        )
        if site_record is None:
            raise HTTPException(status_code=404, detail="Site not found")
        query = query.filter(ChatHistory.site_id == site_id)

    messages = (
        query.order_by(ChatHistory.created_at.desc(), ChatHistory.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return list(reversed(messages))
