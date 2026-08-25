"""Chat API schemas."""

from pydantic import BaseModel, Field


class CreateSessionRequest(BaseModel):
    title: str | None = None


class CreateSessionResponse(BaseModel):
    session_id: str


class PostMessageRequest(BaseModel):
    content: str = Field(min_length=1)
    context: dict[str, str] | None = None


class PostMessageResponse(BaseModel):
    session_id: str
    trace_id: str
    role: str = "assistant"
    content: str
    model: str
    status: str = "ok"
