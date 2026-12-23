from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, HttpUrl

class ScrapeRequest(BaseModel):
    url: HttpUrl
    mode: Literal['specific', 'whole']

class ScrapeResponse(BaseModel):
    site_id: int
    status: str
    pages_count: int

class SiteInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    url: str
    mode: str
    status: str
    error: str | None = None
    pages_count: int
    created_at: datetime


class SitePageInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    url: str
    title: str | None
    extraction_status: str
    extracted_chars: int
    created_at: datetime
