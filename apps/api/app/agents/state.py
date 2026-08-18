"""LangGraph agent state and graph entrypoints.

Phase 2 wires Intent → Planner → Retriever → Tool → Reflection
→ Approval → Execution → Reporter.
"""

from __future__ import annotations

from typing import Any, Literal, TypedDict


class IntentState(TypedDict, total=False):
    type: Literal["query", "diagnose", "mutate", "generate", "explain"]
    confidence: float


class AgentState(TypedDict, total=False):
    trace_id: str
    user_id: str
    message: str
    intent: IntentState
    entities: dict[str, Any]
    plan: list[dict[str, Any]]
    observations: list[dict[str, Any]]
    rag_citations: list[dict[str, Any]]
    risk_level: Literal["read", "low", "high", "critical"]
    approval: dict[str, Any]
    final_report: str | None


def build_graph():  # pragma: no cover - wired in Phase 2
    """Return compiled LangGraph StateGraph when dependencies are installed."""
    raise NotImplementedError("Install agent extras and implement nodes in Phase 2")
