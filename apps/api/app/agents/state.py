"""LangGraph agent shared state."""

from __future__ import annotations

from typing import Any, Literal, TypedDict


class IntentState(TypedDict, total=False):
    type: Literal["chat", "query", "observe", "diagnose", "mutate", "generate", "explain"]
    confidence: float


class AgentState(TypedDict, total=False):
    trace_id: str
    session_id: str
    user_id: str
    message: str
    context: dict[str, str]
    intent: IntentState
    entities: dict[str, Any]
    needs_rag: bool
    needs_cluster: bool
    needs_write: bool
    plan: list[dict[str, Any]]
    observations: list[dict[str, Any]]
    rag_citations: list[dict[str, Any]]
    risk_level: Literal["read", "low", "high", "critical"]
    approval: dict[str, Any]
    tool_rounds: int
    need_more_tools: bool
    node_trace: list[dict[str, Any]]
    final_report: str | None
    model: str
