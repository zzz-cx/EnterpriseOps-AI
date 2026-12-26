"""Chat application service — LangGraph orchestration + RAG + HITL + SSE streaming."""

from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy.orm import Session

from app.agents.runner import (
    extract_interrupt_payload,
    run_ops_agent,
    stream_ops_agent,
    timeline_from_state,
)
from app.schemas.chat import CitationOut, PostMessageRequest, PostMessageResponse
from app.services import chat_store


def new_session_id() -> str:
    return f"sess_{uuid.uuid4().hex[:16]}"


def new_trace_id() -> str:
    return f"trace_{uuid.uuid4().hex}"


def _format_pending_approval_markdown(interrupt_payload: dict[str, Any]) -> str:
    approval_id = str(interrupt_payload.get("approval_id") or "")
    tool_name = str(interrupt_payload.get("tool") or "")
    ns = str(interrupt_payload.get("namespace") or "")
    args_str = json.dumps(interrupt_payload.get("args") or {}, ensure_ascii=False)
    return (
        f"## 等待人工审批\n\n"
        f"该操作属于高风险写变更，已挂起并创建审批单 `{approval_id}`：\n"
        f"- **工具**：`{tool_name}`\n"
        f"- **命名空间**：`{ns}`\n"
        f"- **参数**：`{args_str}`\n"
        f"- **参数哈希（SHA-256）**：`{interrupt_payload.get('args_sha256', '')}`\n\n"
        f"请审批人通过 `POST /api/v1/approvals/{approval_id}/approve` 批准，或 `reject` 驳回。"
    )


def _finalize_response(
    db: Session,
    *,
    session_id: str,
    trace_id: str,
    state: dict[str, Any],
) -> PostMessageResponse:
    cite_json = state.get("rag_citations") or []
    model = state.get("model") or "unknown"
    timeline = timeline_from_state(state)
    interrupt_payload = extract_interrupt_payload(state)

    if interrupt_payload is not None:
        approval_id: str | None = str(interrupt_payload.get("approval_id") or "")
        content = _format_pending_approval_markdown(interrupt_payload)
        status = "pending_approval"
    else:
        approval_id = None
        content = state.get("final_report") or "未能生成报告"
        status = "ok"

    chat_store.add_message(
        db,
        session_id=session_id,
        role="assistant",
        content=content,
        trace_id=trace_id,
        model=model,
        citations={"items": cite_json, "node_trace": timeline, "approval": interrupt_payload},
    )
    db.commit()

    return PostMessageResponse(
        session_id=session_id,
        trace_id=trace_id,
        content=content,
        model=model,
        status=status,
        approval_id=approval_id,
        approval=interrupt_payload,
        citations=[CitationOut(**c) for c in cite_json if isinstance(c, dict)],
        node_trace=timeline,
    )


def _sse_frame(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def reply_message(
    db: Session,
    session_id: str,
    body: PostMessageRequest,
) -> PostMessageResponse:
    trace_id = new_trace_id()
    cluster = (body.context or {}).get("cluster")
    namespace = (body.context or {}).get("namespace")

    chat_store.ensure_session(
        db,
        session_id,
        title=body.content[:40],
        cluster=cluster,
        namespace=namespace,
    )
    chat_store.add_message(
        db, session_id=session_id, role="user", content=body.content, trace_id=trace_id
    )

    history_rows = chat_store.list_messages(db, session_id)
    history = [{"role": m.role, "content": m.content} for m in history_rows if m.role in {"user", "assistant"}]

    state = await asyncio.to_thread(
        run_ops_agent,
        db=db,
        session_id=session_id,
        message=body.content,
        context=body.context or {},
        history=history[:-1],
        trace_id=trace_id,
    )
    return _finalize_response(db, session_id=session_id, trace_id=trace_id, state=state)


async def stream_reply_message(
    db: Session,
    session_id: str,
    body: PostMessageRequest,
) -> AsyncIterator[str]:
    """Yield SSE frames: meta -> node* -> token* -> done (or error)."""
    trace_id = new_trace_id()
    cluster = (body.context or {}).get("cluster")
    namespace = (body.context or {}).get("namespace")

    chat_store.ensure_session(
        db,
        session_id,
        title=body.content[:40],
        cluster=cluster,
        namespace=namespace,
    )
    chat_store.add_message(
        db, session_id=session_id, role="user", content=body.content, trace_id=trace_id
    )
    db.commit()

    history_rows = chat_store.list_messages(db, session_id)
    history = [{"role": m.role, "content": m.content} for m in history_rows if m.role in {"user", "assistant"}]

    yield _sse_frame("meta", {"session_id": session_id, "trace_id": trace_id})

    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue()

    def push(event: str, payload: Any) -> None:
        loop.call_soon_threadsafe(queue.put_nowait, (event, payload))

    def on_node(step: dict[str, Any], full_trace: list[dict[str, Any]]) -> None:
        push("node", {"step": step, "node_trace": full_trace})

    def on_token(delta: str) -> None:
        push("token", {"delta": delta})

    def worker() -> None:
        worker_db = None
        try:
            # Use a thread-local SQLAlchemy Session when running with real Postgres DB
            # so background worker never shares a psycopg connection across threads.
            if hasattr(db, "bind") and db.bind is not None:
                from app.db.session import SessionLocal

                worker_db = SessionLocal()
                run_db = worker_db
            else:
                run_db = db
            state = stream_ops_agent(
                db=run_db,
                session_id=session_id,
                message=body.content,
                context=body.context or {},
                history=history[:-1],
                trace_id=trace_id,
                on_node=on_node,
                on_token=on_token,
            )
            push("_complete", state)
        except Exception as exc:  # noqa: BLE001
            push("_error", str(exc))
        finally:
            if worker_db is not None:
                worker_db.close()

    task = asyncio.create_task(asyncio.to_thread(worker))
    try:
        while True:
            try:
                event, payload = await asyncio.wait_for(queue.get(), timeout=8.0)
            except TimeoutError:
                # Keep-alive SSE comment prevents browser/proxy from dropping idle streams
                yield ": keepalive\n\n"
                continue
            if event == "_complete":
                resp = _finalize_response(db, session_id=session_id, trace_id=trace_id, state=payload)
                yield _sse_frame("done", resp.model_dump())
                break
            if event == "_error":
                db.rollback()
                yield _sse_frame("error", {"detail": payload})
                break
            yield _sse_frame(event, payload)
    finally:
        await task
