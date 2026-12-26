from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.chat import (
    CreateSessionRequest,
    CreateSessionResponse,
    PostMessageRequest,
    PostMessageResponse,
)
from app.services import chat as chat_service
from app.services import chat_store

router = APIRouter()


@router.post("/sessions", response_model=CreateSessionResponse)
async def create_session(
    body: CreateSessionRequest,
    db: Session = Depends(get_db),
) -> CreateSessionResponse:
    session_id = chat_service.new_session_id()
    ctx = body.context or {}
    chat_store.ensure_session(
        db,
        session_id,
        title=body.title or "新对话",
        cluster=ctx.get("cluster"),
        namespace=ctx.get("namespace"),
    )
    db.commit()
    return CreateSessionResponse(session_id=session_id)


@router.post("/sessions/{session_id}/messages", response_model=PostMessageResponse)
async def post_message(
    session_id: str,
    body: PostMessageRequest,
    db: Session = Depends(get_db),
) -> PostMessageResponse:
    try:
        return await chat_service.reply_message(db, session_id, body)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        raise HTTPException(status_code=502, detail=f"LLM/RAG request failed: {exc}") from exc


@router.post("/sessions/{session_id}/messages/stream")
async def post_message_stream(
    session_id: str,
    body: PostMessageRequest,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    return StreamingResponse(
        chat_service.stream_reply_message(db, session_id, body),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/sessions/{session_id}")
async def get_session(session_id: str, db: Session = Depends(get_db)) -> dict:
    messages = chat_store.list_messages(db, session_id)
    return {
        "session_id": session_id,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "trace_id": m.trace_id,
                "model": m.model,
                "citations": m.citations,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in messages
        ],
    }
