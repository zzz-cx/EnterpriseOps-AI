"""Intent recognition node with zero-LLM fast-path for greetings and capability routing flags."""

from __future__ import annotations

import re

from langchain_core.runnables import RunnableConfig

from app.agents.nodes._util import append_trace, parse_json_object
from app.llm.router import get_llm_router

_PROMPT = (
    "You are an ops intent classifier. Return JSON only:\n"
    '{"type":"chat|query|observe|diagnose|mutate|generate|explain","confidence":0.0,'
    '"entities":{"cluster":"","namespace":"","workload":""}}\n'
    "Rules:\n"
    "- chat = greeting, smalltalk, thanks, asking who you are or what you can do (no RAG, no cluster tools)\n"
    "- query = docs/concepts/principles/howto ONLY when no live cluster data is needed (uses RAG)\n"
    "- generate = generate YAML/manifests/configs (uses RAG, no cluster mutation)\n"
    "- observe = ask for LIVE cluster/pod/node/deployment STATUS, LIST, or LOGS\n"
    "- diagnose = failure root-cause / why restart / CrashLoop / OOM / 503 / latency spike (uses RAG + cluster + metrics)\n"
    "- explain = explain an error/event text\n"
    "- mutate = change/restart/scale/rollback a cluster workload (requires HITL approval)\n"
    "User question follows."
)

_CHAT_EXACT = {
    "你好",
    "你好呀",
    "您好",
    "嗨",
    "哈喽",
    "hi",
    "hello",
    "hey",
    "在吗",
    "在不在",
    "早上好",
    "上午好",
    "下午好",
    "晚上好",
    "谢谢",
    "感谢",
    "多谢",
    "thanks",
    "thank you",
    "你是谁",
    "你能做什么",
    "你可以做什么",
    "介绍一下你自己",
}

_LIVE_HINTS = (
    "状态",
    "现状",
    "运行",
    "集群",
    "节点",
    "有哪些",
    "查看",
    "查一下",
    "列出",
    "list",
    "status",
    "pod",
    "pods",
    "node",
    "nodes",
    "deployment",
    "健康",
)


def _is_fast_chat(message: str) -> bool:
    cleaned = re.sub(r"[\s!！?？.,。，~～]+", "", (message or "").strip().lower())
    return cleaned in _CHAT_EXACT


def _wants_live_cluster(message: str) -> bool:
    m = (message or "").lower()
    return any(h.lower() in m for h in _LIVE_HINTS)


def _routing_flags(intent_type: str) -> tuple[bool, bool, bool, str]:
    """Return (needs_rag, needs_cluster, needs_write, risk_level)."""
    if intent_type == "chat":
        return False, False, False, "read"
    if intent_type in {"query", "explain"}:
        return True, False, False, "read"
    if intent_type == "generate":
        return True, False, False, "low"
    if intent_type == "observe":
        return False, True, False, "read"
    if intent_type == "diagnose":
        return True, True, False, "read"
    if intent_type == "mutate":
        return False, True, True, "high"
    return True, False, False, "read"


def run(state: dict, config: RunnableConfig) -> dict:
    msg = state.get("message") or ""
    ctx = state.get("context") or {}

    if _is_fast_chat(msg):
        entities = {k: ctx[k] for k in ("cluster", "namespace") if ctx.get(k)}
        return {
            "intent": {"type": "chat", "confidence": 1.0},
            "entities": entities,
            "needs_rag": False,
            "needs_cluster": False,
            "needs_write": False,
            "risk_level": "read",
            "node_trace": append_trace(state, "intent", "chat (fast-path)"),
        }

    router = get_llm_router()
    raw = router.chat(
        [
            {"role": "system", "content": _PROMPT},
            {"role": "user", "content": msg},
        ],
        role="intent",
        temperature=0.0,
        max_tokens=300,
    )
    data = parse_json_object(raw)
    intent_type = data.get("type") or "query"
    allowed = {"chat", "query", "observe", "diagnose", "mutate", "generate", "explain"}
    if intent_type not in allowed:
        intent_type = "query"

    # Heuristic: status/list questions must hit live tools, not RAG-only query
    if intent_type == "query" and _wants_live_cluster(msg):
        intent_type = "observe"

    conf = float(data.get("confidence") or 0.5)
    entities = data.get("entities") if isinstance(data.get("entities"), dict) else {}
    for k in ("cluster", "namespace"):
        if ctx.get(k) and not entities.get(k):
            entities[k] = ctx[k]

    needs_rag, needs_cluster, needs_write, risk = _routing_flags(intent_type)

    return {
        "intent": {"type": intent_type, "confidence": conf},
        "entities": entities,
        "needs_rag": needs_rag,
        "needs_cluster": needs_cluster,
        "needs_write": needs_write,
        "risk_level": risk,
        "model": router.model_for("intent"),
        "node_trace": append_trace(state, "intent", intent_type),
    }
