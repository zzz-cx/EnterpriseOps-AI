"""Chat application service — Phase 1: single-turn LLM reply via LLMRouter."""

from __future__ import annotations

import asyncio
import uuid

from app.llm.router import get_llm_router
from app.schemas.chat import PostMessageRequest, PostMessageResponse

_SYSTEM = (
    "你是 EnterpriseOps AI 运维助手。"
    "只基于用户提供的信息作答；不确定时明确说明证据不足。"
    "不要编造集群状态、日志或指标。"
    "当前阶段尚未接入实时集群工具。"
)


def new_session_id() -> str:
    return f"sess_{uuid.uuid4().hex[:16]}"


def new_trace_id() -> str:
    return f"trace_{uuid.uuid4().hex}"


async def reply_message(session_id: str, body: PostMessageRequest) -> PostMessageResponse:
    router = get_llm_router()
    trace_id = new_trace_id()

    messages: list[dict[str, str]] = [{"role": "system", "content": _SYSTEM}]
    if body.context:
        ctx = ", ".join(f"{k}={v}" for k, v in body.context.items())
        messages.append({"role": "system", "content": f"用户上下文：{ctx}"})
    messages.append({"role": "user", "content": body.content})

    content = await asyncio.to_thread(
        router.chat,
        messages,
        role="intent",
        temperature=0.2,
        max_tokens=1024,
    )

    return PostMessageResponse(
        session_id=session_id,
        trace_id=trace_id,
        content=content,
        model=router.model_for("intent"),
    )
