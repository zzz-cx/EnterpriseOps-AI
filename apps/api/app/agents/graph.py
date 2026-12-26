"""Compile EnterpriseOps LangGraph workflow with differentiated conditional routing."""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any, Literal

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agents.nodes import approval, execution, intent, planner, reflection, reporter, retriever, tool
from app.agents.state import AgentState
from app.core.config import get_settings

logger = logging.getLogger(__name__)

_pg_conn: Any | None = None


def _pg_conninfo(database_url: str) -> str:
    """Convert SQLAlchemy psycopg URL to libpq/psycopg3 connection string."""
    if database_url.startswith("postgresql+psycopg://"):
        return "postgresql://" + database_url[len("postgresql+psycopg://") :]
    return database_url


def create_checkpointer() -> Any:
    """Build PostgresSaver when configured & reachable, otherwise fall back to MemorySaver."""
    global _pg_conn
    settings = get_settings()
    mode = (settings.langgraph_checkpointer or "auto").lower()
    if mode == "memory":
        return MemorySaver()

    try:
        import psycopg
        from psycopg.rows import dict_row
        from langgraph.checkpoint.postgres import PostgresSaver

        conninfo = _pg_conninfo(settings.database_url)
        conn = psycopg.connect(
            conninfo,
            autocommit=True,
            prepare_threshold=0,
            row_factory=dict_row,
            connect_timeout=3,
        )
        saver = PostgresSaver(conn)
        saver.setup()
        _pg_conn = conn
        logger.info("LangGraph checkpointer initialized: PostgresSaver")
        return saver
    except Exception as exc:  # noqa: BLE001
        if mode == "postgres":
            raise
        logger.warning("PostgresSaver unavailable (%s); falling back to MemorySaver", exc)
        return MemorySaver()


def _route_after_intent(state: AgentState) -> Literal["planner", "retriever", "reporter"]:
    intent_type = (state.get("intent") or {}).get("type") or "query"
    if intent_type == "chat":
        return "reporter"
    if state.get("needs_cluster"):
        return "planner"
    if state.get("needs_rag"):
        return "retriever"
    return "reporter"


def _route_after_planner(state: AgentState) -> Literal["retriever", "tool"]:
    if state.get("needs_rag"):
        return "retriever"
    return "tool"


def _route_after_retriever(state: AgentState) -> Literal["tool", "reporter"]:
    if state.get("needs_cluster"):
        return "tool"
    return "reporter"


def _route_after_tool(state: AgentState) -> Literal["reflection", "approval", "reporter"]:
    if state.get("needs_write"):
        return "approval"
    intent_type = (state.get("intent") or {}).get("type") or ""
    if intent_type in {"diagnose", "explain"}:
        return "reflection"
    return "reporter"


def _route_after_reflection(state: AgentState) -> Literal["tool", "approval", "reporter"]:
    if state.get("need_more_tools"):
        return "tool"
    if state.get("needs_write"):
        return "approval"
    return "reporter"


def build_graph(checkpointer: Any | None = None):
    g: StateGraph = StateGraph(AgentState)
    g.add_node("intent", intent.run)
    g.add_node("planner", planner.run)
    g.add_node("retriever", retriever.run)
    g.add_node("tool", tool.run)
    g.add_node("reflection", reflection.run)
    g.add_node("approval", approval.run)
    g.add_node("execution", execution.run)
    g.add_node("reporter", reporter.run)

    g.add_edge(START, "intent")
    g.add_conditional_edges(
        "intent",
        _route_after_intent,
        {"planner": "planner", "retriever": "retriever", "reporter": "reporter"},
    )
    g.add_conditional_edges(
        "planner",
        _route_after_planner,
        {"retriever": "retriever", "tool": "tool"},
    )
    g.add_conditional_edges(
        "retriever",
        _route_after_retriever,
        {"tool": "tool", "reporter": "reporter"},
    )
    g.add_conditional_edges(
        "tool",
        _route_after_tool,
        {"reflection": "reflection", "approval": "approval", "reporter": "reporter"},
    )
    g.add_conditional_edges(
        "reflection",
        _route_after_reflection,
        {"tool": "tool", "approval": "approval", "reporter": "reporter"},
    )
    g.add_edge("approval", "execution")
    g.add_edge("execution", "reporter")
    g.add_edge("reporter", END)

    return g.compile(checkpointer=checkpointer or MemorySaver())


@lru_cache
def get_compiled_graph():
    return build_graph(checkpointer=create_checkpointer())
