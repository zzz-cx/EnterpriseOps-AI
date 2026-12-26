"""Approval gate — HITL interrupt() + Postgres approval record persistence."""

from __future__ import annotations

from langchain_core.runnables import RunnableConfig
from langgraph.types import interrupt

from app.agents.nodes._util import append_trace, cfg_get


def _find_write_spec(state: dict) -> dict | None:
    for step in state.get("plan") or []:
        if step.get("action") == "approval.request" and isinstance(step.get("args"), dict):
            spec = step["args"]
            if spec.get("tool"):
                return spec
    return None


def run(state: dict, config: RunnableConfig) -> dict:
    risk = state.get("risk_level") or "read"
    required = risk in {"high", "critical"}
    if not required:
        approval = {"required": False, "status": "n/a", "note": ""}
        return {
            "approval": approval,
            "node_trace": append_trace(state, "approval", "n/a"),
        }

    spec = _find_write_spec(state) or {
        "tool": "k8s.restart_deployment",
        "args": {
            "namespace": (state.get("entities") or {}).get("namespace") or "default",
            "name": (state.get("entities") or {}).get("workload") or "app",
        },
        "risk_level": risk,
    }
    tool_name = str(spec["tool"])
    tool_args = dict(spec.get("args") or {})
    ns = str(tool_args.get("namespace") or "default")
    from app.services.approvals import canonical_args_sha256, create_approval

    args_hash = canonical_args_sha256(tool_name, tool_args)

    db = cfg_get(config, "db")
    thread_id = str(cfg_get(config, "thread_id") or f"{state.get('session_id', 's')}:{state.get('trace_id', 't')}")
    approval_id = (state.get("approval") or {}).get("approval_id")

    if db is not None and not approval_id:
        rec = create_approval(
            db,
            session_id=str(state.get("session_id") or ""),
            trace_id=str(state.get("trace_id") or ""),
            thread_id=thread_id,
            tool=tool_name,
            namespace=ns,
            args=tool_args,
            risk_level=risk,
            requester=str(state.get("user_id") or "sre-user"),
        )
        approval_id = rec.id
        db.commit()

    interrupt_payload = {
        "approval_id": approval_id or f"appr_mem_{state.get('trace_id', 'unknown')}",
        "tool": tool_name,
        "namespace": ns,
        "args": tool_args,
        "args_sha256": args_hash,
        "risk_level": risk,
        "message": f"写操作 {tool_name}（namespace={ns}）需要人工审批后执行。",
    }

    # Pause LangGraph execution until an approver approves/rejects via /api/v1/approvals/{id}/...
    decision = interrupt(interrupt_payload)

    approved = bool(isinstance(decision, dict) and decision.get("approved"))
    approval = {
        "required": True,
        "approval_id": interrupt_payload["approval_id"],
        "tool": tool_name,
        "namespace": ns,
        "args": tool_args,
        "args_sha256": args_hash,
        "status": "approved" if approved else "rejected",
        "approver": (decision or {}).get("approver") if isinstance(decision, dict) else None,
        "ticket": (decision or {}).get("ticket") if isinstance(decision, dict) else None,
        "reason": (decision or {}).get("reason") if isinstance(decision, dict) else None,
    }
    return {
        "approval": approval,
        "node_trace": append_trace(state, "approval", approval["status"]),
    }
