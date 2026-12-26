"""Run and resume the compiled agent graph for user messages and HITL approvals."""

from __future__ import annotations

import uuid
from typing import Any

from langgraph.types import Command
from sqlalchemy.orm import Session

from app.agents.graph import get_compiled_graph
from app.agents.state import AgentState


def extract_interrupt_payload(state: dict[str, Any]) -> dict[str, Any] | None:
    """Extract the first LangGraph interrupt() payload if the graph paused for HITL approval."""
    interrupts = state.get("__interrupt__")
    if not interrupts:
        return None
    first = interrupts[0]
    val = getattr(first, "value", first)
    return val if isinstance(val, dict) else {"value": val}


def run_ops_agent(
    *,
    db: Session,
    session_id: str,
    message: str,
    context: dict[str, str] | None = None,
    history: list[dict[str, str]] | None = None,
    trace_id: str | None = None,
    graph: Any | None = None,
) -> AgentState:
    compiled = graph or get_compiled_graph()
    tid = trace_id or f"trace_{uuid.uuid4().hex}"
    thread_id = f"{session_id}:{tid}"
    initial: AgentState = {
        "trace_id": tid,
        "session_id": session_id,
        "message": message,
        "context": context or {},
        "plan": [],
        "observations": [],
        "rag_citations": [],
        "node_trace": [],
        "tool_rounds": 0,
        "need_more_tools": False,
        "final_report": None,
    }
    result = compiled.invoke(
        initial,
        config={
            "configurable": {
                "thread_id": thread_id,
                "db": db,
                "history": history or [],
            }
        },
    )
    return result  # type: ignore[return-value]


def resume_ops_agent(
    *,
    db: Session,
    thread_id: str,
    decision: dict[str, Any],
    history: list[dict[str, str]] | None = None,
    graph: Any | None = None,
) -> AgentState:
    """Resume a LangGraph thread paused at approval.interrupt()."""
    compiled = graph or get_compiled_graph()
    result = compiled.invoke(
        Command(resume=decision),
        config={
            "configurable": {
                "thread_id": thread_id,
                "db": db,
                "history": history or [],
            }
        },
    )
    return result  # type: ignore[return-value]


def stream_ops_agent(
    *,
    db: Session,
    session_id: str,
    message: str,
    context: dict[str, str] | None = None,
    history: list[dict[str, str]] | None = None,
    trace_id: str | None = None,
    graph: Any | None = None,
    on_node: Any | None = None,
    on_token: Any | None = None,
) -> AgentState:
    """Run the compiled agent graph with real-time per-node and reporter token callbacks."""
    compiled = graph or get_compiled_graph()
    tid = trace_id or f"trace_{uuid.uuid4().hex}"
    thread_id = f"{session_id}:{tid}"
    initial: AgentState = {
        "trace_id": tid,
        "session_id": session_id,
        "message": message,
        "context": context or {},
        "plan": [],
        "observations": [],
        "rag_citations": [],
        "node_trace": [],
        "tool_rounds": 0,
        "need_more_tools": False,
        "final_report": None,
    }
    accumulated: dict[str, Any] = dict(initial)
    config = {
        "configurable": {
            "thread_id": thread_id,
            "db": db,
            "history": history or [],
            "on_token": on_token,
        }
    }
    for update in compiled.stream(initial, config=config, stream_mode="updates"):
        if not isinstance(update, dict):
            continue
        for node_name, node_out in update.items():
            if node_name == "__interrupt__":
                accumulated["__interrupt__"] = node_out
                continue
            if isinstance(node_out, dict):
                accumulated.update(node_out)
                if callable(on_node):
                    trace_list = list(accumulated.get("node_trace") or [])
                    last_step = trace_list[-1] if trace_list else {"node": node_name, "detail": ""}
                    on_node(last_step, trace_list)
    return accumulated  # type: ignore[return-value]


def timeline_from_state(state: dict[str, Any]) -> list[dict[str, Any]]:
    return list(state.get("node_trace") or [])
