from pydantic import BaseModel, Field

class ChatRequest(BaseModel):
    site_id: int
    question: str = Field(min_length=1, max_length=500)

class ChatResponse(BaseModel):
    answer: str
    sources: list[str] = Field(default_factory=list)


class ChatJobCreated(BaseModel):
    job_id: int
    status: str

class ChatJobStatus(BaseModel):
    status: str
    answer: str | None = None
    sources: list[str] = Field(default_factory=list)
    error: str | None = None