import json
from datetime import timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from livekit import api as livekit_api
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.config.settings import (
    DEEPGRAM_API_KEY,
    Groq_API_KEY,
    LIVEKIT_AGENT_NAME,
    LIVEKIT_API_KEY,
    LIVEKIT_API_SECRET,
    LIVEKIT_URL,
)
from backend.database.connection import get_db
from backend.database.models import site as Site, user as User
from backend.schemas.voice import VoiceSessionRequest, VoiceSessionResponse

router = APIRouter(prefix="/voice", tags=["voice"])

TOKEN_TTL = timedelta(minutes=30)


def _ensure_voice_configured() -> None:
    """Raise 503 if any credential needed for live voice is missing."""
    if not (LIVEKIT_API_KEY and LIVEKIT_API_SECRET and LIVEKIT_URL):
        raise HTTPException(
            status_code=503,
            detail=(
                "Live voice is not configured. Set LIVEKIT_URL, "
                "LIVEKIT_API_KEY, and LIVEKIT_API_SECRET."
            ),
        )
    if not (DEEPGRAM_API_KEY and Groq_API_KEY):
        raise HTTPException(
            status_code=503,
            detail="Live voice also requires DEEPGRAM_API_KEY and GROQ_API_KEY.",
        )


def _get_ready_site(db: Session, site_id: int, user_id: int) -> Site:
    """Return the user's site, or raise 404 / 409."""
    site = (
        db.query(Site)
        .filter(Site.id == site_id, Site.user_id == user_id)
        .first()
    )
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")
    if site.status != "ready":
        raise HTTPException(status_code=409, detail="Site is not ready for chat")
    return site


def _build_access_token(
    *,
    identity: str,
    display_name: str,
    room_name: str,
    metadata: str,
) -> str:
    """Create a LiveKit JWT that also dispatches the voice agent to the room."""
    room_config = livekit_api.RoomConfiguration(
        agents=[
            livekit_api.RoomAgentDispatch(
                agent_name=LIVEKIT_AGENT_NAME,
                metadata=metadata,
            )
        ]
    )
    grants = livekit_api.VideoGrants(
        room_join=True,
        room=room_name,
        can_publish=True,
        can_subscribe=True,
        can_publish_data=True,
    )
    return (
        livekit_api.AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET)
        .with_identity(identity)
        .with_name(display_name)
        .with_metadata(metadata)
        .with_grants(grants)
        .with_room_config(room_config)
        .with_ttl(TOKEN_TTL)
        .to_jwt()
    )


@router.post("/session", response_model=VoiceSessionResponse)
def create_voice_session(
    request: VoiceSessionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> VoiceSessionResponse:
    _ensure_voice_configured()
    _get_ready_site(db, request.site_id, current_user.id)

    room_name = f"site-{request.site_id}-{uuid4().hex}"
    identity = f"user-{current_user.id}-{uuid4().hex[:8]}"
    # site_id integer hi rehna chahiye, agent isi ko validate karta hai.
    metadata = json.dumps({"site_id": request.site_id})

    token = _build_access_token(
        identity=identity,
        display_name=current_user.username or identity,
        room_name=room_name,
        metadata=metadata,
    )
    return VoiceSessionResponse(url=LIVEKIT_URL, room_name=room_name, token=token)