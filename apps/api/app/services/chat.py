"""Chat application service — Phase 1: persist + RAG-augmented reply."""

from __future__ import annotations

import asyncio
import uuid

from sqlalchemy.orm import Session

from app.llm.router import get_llm_router
from app.rag.service import citations_to_json, format_citations_for_prompt, retrieve_citations
from app.schemas.chat import CitationOut, PostMessageRequest, PostMessageResponse
from app.services import chat_store

_SYSTEM = (
    "你是 EnterpriseOps AI 运维助手。"
    "优先依据知识库引用作答，并用 [n] 标注来源。"
    "不确定或知识库未覆盖时，明确说明证据不足，不要编造集群实时状态。"
    "当前阶段若未调用集群工具，不得声称已查询到 Pod/指标实况。"
)


def new_session_id() -> str:
    return f"sess_{uuid.uuid4().hex[:16]}"


def new_trace_id() -> str:
    return f"trace_{uuid.uuid4().hex}"


async def reply_message(
    db: Session,
    session_id: str,
    body: PostMessageRequest,
) -> PostMessageResponse:
    router = get_llm_router()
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
    chat_store.add_message(db, session_id=session_id, role="user", content=body.content, trace_id=trace_id)

    citations = await asyncio.to_thread(retrieve_citations, db, body.content)
    citation_prompt = format_citations_for_prompt(citations)

    messages: list[dict[str, str]] = [{"role": "system", "content": _SYSTEM}]
    if body.context:
        ctx = ", ".join(f"{k}={v}" for k, v in body.context.items())
        messages.append({"role": "system", "content": f"用户上下文：{ctx}"})
    if citation_prompt:
        messages.append({"role": "system", "content": citation_prompt})

    history = chat_store.list_messages(db, session_id)
    # include prior turns (excluding the user msg we just added is fine — it's last)
    for m in history[-8:]:
        if m.role in {"user", "assistant"}:
            messages.append({"role": m.role, "content": m.content})

    content = await asyncio.to_thread(
        router.chat,
        messages,
        role="intent",
        temperature=0.2,
        max_tokens=1500,
    )
    cite_json = citations_to_json(citations)
    chat_store.add_message(
        db,
        session_id=session_id,
        role="assistant",
        content=content,
        trace_id=trace_id,
        model=router.model_for("intent"),
        citations=cite_json,
    )
    db.commit()

    return PostMessageResponse(
        session_id=session_id,
        trace_id=trace_id,
        content=content,
        model=router.model_for("intent"),
        citations=[CitationOut(**c) for c in cite_json],
    )
