from pydantic import BaseModel, Field


class VoiceSessionRequest(BaseModel):
    site_id: int = Field(ge=1)


class VoiceSessionResponse(BaseModel):
    url: str
    room_name: str
    token: str
