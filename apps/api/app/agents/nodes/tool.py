"""Tool calling node — invokes Go tool-runner for read-only k8s.* and prom.* actions."""

from __future__ import annotations

from langchain_core.runnables import RunnableConfig

from app.agents.nodes._util import append_trace
from app.tools.client import get_tool_runner

_READ_PREFIXES = ("k8s.", "prom.")
_WRITE_TOOLS = {"k8s.restart_deployment", "k8s.scale_deployment", "k8s.delete_pod", "k8s.apply"}


def run(state: dict, config: RunnableConfig) -> dict:
    plan = state.get("plan") or []
    observations = list(state.get("observations") or [])
    rounds = int(state.get("tool_rounds") or 0) + 1
    entities = state.get("entities") or {}
    ctx = state.get("context") or {}
    trace_id = state.get("trace_id")

    pending = [
        p
        for p in plan
        if str(p.get("action", "")).startswith(_READ_PREFIXES)
        and str(p.get("action", "")) not in _WRITE_TOOLS
    ]
    if not pending:
        observations.append({"ok": True, "tool": "noop", "data": {"note": "no cluster tool required"}})
        return {
            "observations": observations,
            "tool_rounds": rounds,
            "need_more_tools": False,
            "node_trace": append_trace(state, "tool", f"round={rounds}"),
        }

    client = get_tool_runner()
    for step in pending[:5]:
        action = str(step.get("action"))
        args = dict(step.get("args") or {})
        if not args.get("namespace"):
            args["namespace"] = entities.get("namespace") or ctx.get("namespace") or "default"
        if not args.get("name") and entities.get("workload"):
            if action != "k8s.get_pod":
                args.setdefault("workload", entities.get("workload"))
        try:
            result = client.invoke(action, args, trace_id=trace_id)
            observations.append(
                {
                    "ok": bool(result.get("ok", True)),
                    "tool": action,
                    "data": result.get("data"),
                    "error": result.get("error"),
                    "evidence_ref": result.get("evidence_ref"),
                    "latency_ms": result.get("latency_ms"),
                }
            )
        except Exception as exc:  # noqa: BLE001
            observations.append(
                {
                    "ok": False,
                    "tool": action,
                    "data": {"args": args},
                    "error": str(exc),
                }
            )

    return {
        "observations": observations,
        "tool_rounds": rounds,
        "need_more_tools": False,
        "node_trace": append_trace(state, "tool", f"round={rounds} tools={len(pending[:5])}"),
    }
