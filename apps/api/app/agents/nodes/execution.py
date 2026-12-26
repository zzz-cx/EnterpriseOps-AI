"""Execution node — invokes Go tool-runner write tools with one-time approval ticket."""

from __future__ import annotations

from langchain_core.runnables import RunnableConfig

from app.agents.nodes._util import append_trace, cfg_get
from app.tools.client import get_tool_runner


def run(state: dict, config: RunnableConfig) -> dict:
    approval = dict(state.get("approval") or {})
    observations = list(state.get("observations") or [])

    if not approval.get("required"):
        return {
            "observations": observations,
            "node_trace": append_trace(state, "execution", "skipped"),
        }

    if approval.get("status") != "approved" or not approval.get("ticket"):
        reason = approval.get("reason") or "approval not granted or missing one-time ticket"
        observations.append(
            {
                "ok": False,
                "tool": approval.get("tool") or "execution.skip",
                "data": {"reason": reason, "status": approval.get("status")},
                "error": reason,
            }
        )
        return {
            "observations": observations,
            "node_trace": append_trace(state, "execution", "rejected"),
        }

    tool_name = str(approval["tool"])
    tool_args = dict(approval.get("args") or {})
    ticket = str(approval["ticket"])
    trace_id = state.get("trace_id")

    client = get_tool_runner()
    try:
        res = client.invoke(tool_name, tool_args, approval_ticket=ticket, trace_id=trace_id)
        ok = bool(res.get("ok"))
        obs = {
            "ok": ok,
            "tool": tool_name,
            "data": res.get("data"),
            "error": res.get("error"),
            "evidence_ref": res.get("evidence_ref"),
            "latency_ms": res.get("latency_ms"),
        }
    except Exception as exc:  # noqa: BLE001
        ok = False
        obs = {
            "ok": False,
            "tool": tool_name,
            "data": {"args": tool_args},
            "error": str(exc),
        }

    observations.append(obs)

    # Clear one-time ticket from state after consumption
    approval["ticket"] = None
    approval["execution_ok"] = ok

    db = cfg_get(config, "db")
    if db is not None and approval.get("approval_id"):
        from app.services.approvals import get_approval

        rec = get_approval(db, str(approval["approval_id"]))
        if rec is not None:
            rec.status = "executed" if ok else "failed"
            rec.execution_result = obs
            db.commit()

    return {
        "approval": approval,
        "observations": observations,
        "node_trace": append_trace(state, "execution", "executed" if ok else "failed"),
    }
