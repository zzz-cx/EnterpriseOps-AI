"""Reflection node - decide whether evidence is enough."""

from __future__ import annotations

from langchain_core.runnables import RunnableConfig

from app.agents.nodes._util import append_trace


def run(state: dict, config: RunnableConfig) -> dict:
    cites = state.get("rag_citations") or []
    obs = state.get("observations") or []
    intent = (state.get("intent") or {}).get("type") or "query"
    rounds = int(state.get("tool_rounds") or 0)

    need_more = False
    if intent in {"diagnose", "mutate", "observe"} and rounds < 1:
        need_more = True
    if rounds >= 2:
        need_more = False
    if len(cites) > 0 and rounds >= 1:
        need_more = False

    detail = f"rag={len(cites)} obs={len(obs)} need_more={need_more}"
    return {
        "need_more_tools": need_more,
        "node_trace": append_trace(state, "reflection", detail),
    }
