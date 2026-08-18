from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter()


class CreateSessionRequest(BaseModel):
    title: str | None = None


class CreateSessionResponse(BaseModel):
    session_id: str


class PostMessageRequest(BaseModel):
    content: str = Field(min_length=1)
    context: dict[str, str] | None = None


@router.post("/sessions", response_model=CreateSessionResponse)
async def create_session(_body: CreateSessionRequest) -> CreateSessionResponse:
    # Phase 1: persist session in PostgreSQL
    return CreateSessionResponse(session_id="sess_placeholder")


@router.post("/sessions/{session_id}/messages")
async def post_message(session_id: str, body: PostMessageRequest) -> dict:
    """Skeleton endpoint. Phase 1+ will stream SSE via LangGraph."""
    return {
        "session_id": session_id,
        "trace_id": "trace_placeholder",
        "echo": body.content,
        "status": "accepted",
        "note": "Agent graph not wired yet — see app/agents/",
    }


@router.get("/sessions/{session_id}")
async def get_session(session_id: str) -> dict:
    return {"session_id": session_id, "messages": []}
