"""Chat API schemas."""

from pydantic import BaseModel, Field


class CreateSessionRequest(BaseModel):
    title: str | None = None
    context: dict[str, str] | None = None


class CreateSessionResponse(BaseModel):
    session_id: str


class PostMessageRequest(BaseModel):
    content: str = Field(min_length=1)
    context: dict[str, str] | None = None


class CitationOut(BaseModel):
    chunk_id: str
    document_id: str
    title: str
    source: str
    uri: str
    heading: str | None = None
    score: float = 0.0
    snippet: str = ""


class PostMessageResponse(BaseModel):
    session_id: str
    trace_id: str
    role: str = "assistant"
    content: str
    model: str
    status: str = "ok"
    citations: list[CitationOut] = Field(default_factory=list)
