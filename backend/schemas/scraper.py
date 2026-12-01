from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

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
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        validation_alias="site_metadata",
    )
    created_at: datetime


class SitePageInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    url: str
    title: str | None
    extraction_status: str
    extracted_chars: int
    created_at: datetime


class MetadataExtractionRequest(BaseModel):
    details: list[str] = Field(min_length=1, max_length=20)


class SiteMetadataResponse(BaseModel):
    metadata: dict[str, str | None]