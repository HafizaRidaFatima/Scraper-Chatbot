from datetime import datetime
from pydantic import BaseModel, ConfigDict

class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    role: str
    content: str
    sources: list[str] | None = None
    created_at: datetime