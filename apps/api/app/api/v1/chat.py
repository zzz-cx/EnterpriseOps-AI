from fastapi import APIRouter, HTTPException

from app.schemas.chat import (
    CreateSessionRequest,
    CreateSessionResponse,
    PostMessageRequest,
    PostMessageResponse,
)
from app.services import chat as chat_service

router = APIRouter()


@router.post("/sessions", response_model=CreateSessionResponse)
async def create_session(_body: CreateSessionRequest) -> CreateSessionResponse:
    # Persistence lands in a later Phase 1 step (PostgreSQL).
    return CreateSessionResponse(session_id=chat_service.new_session_id())


@router.post("/sessions/{session_id}/messages", response_model=PostMessageResponse)
async def post_message(session_id: str, body: PostMessageRequest) -> PostMessageResponse:
    try:
        return await chat_service.reply_message(session_id, body)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 — surface provider errors cleanly
        raise HTTPException(status_code=502, detail=f"LLM request failed: {exc}") from exc


@router.get("/sessions/{session_id}")
async def get_session(session_id: str) -> dict:
    return {"session_id": session_id, "messages": [], "note": "history persistence: next step"}
