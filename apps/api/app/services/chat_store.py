"""Chat persistence helpers."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.chat import ChatMessage, ChatSession


def ensure_session(
    db: Session,
    session_id: str,
    *,
    title: str | None = None,
    cluster: str | None = None,
    namespace: str | None = None,
) -> ChatSession:
    session = db.get(ChatSession, session_id)
    if session:
        if title and session.title in {"新对话", "新会话", ""}:
            session.title = title[:200]
        if cluster:
            session.cluster = cluster
        if namespace:
            session.namespace = namespace
        session.updated_at = datetime.now(timezone.utc)
        return session
    session = ChatSession(
        id=session_id,
        title=(title or "新对话")[:200],
        cluster=cluster,
        namespace=namespace,
    )
    db.add(session)
    db.flush()
    return session


def add_message(
    db: Session,
    *,
    session_id: str,
    role: str,
    content: str,
    trace_id: str | None = None,
    model: str | None = None,
    citations: list | dict | None = None,
) -> ChatMessage:
    msg = ChatMessage(
        id=f"msg_{uuid.uuid4().hex[:16]}",
        session_id=session_id,
        role=role,
        content=content,
        trace_id=trace_id,
        model=model,
        citations=citations,
    )
    db.add(msg)
    session = db.get(ChatSession, session_id)
    if session:
        session.updated_at = datetime.now(timezone.utc)
    db.flush()
    return msg


def list_messages(db: Session, session_id: str) -> list[ChatMessage]:
    return list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at.asc())
        )
    )
