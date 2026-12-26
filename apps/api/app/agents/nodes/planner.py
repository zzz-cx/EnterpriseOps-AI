"""Planner node - produce ordered read/prom/write tool and RAG steps."""

from __future__ import annotations

import re

from langchain_core.runnables import RunnableConfig

from app.agents.nodes._util import append_trace

_HTTP_HINTS = ("5xx", "502", "503", "504", "http", "延迟", "latency", "错误率", "error rate")
_SCALE_HINTS = ("扩", "缩", "scale", "replicas", "副本")
_RESTART_HINTS = ("重启", "restart", "rollout")


def _extract_replicas(message: str) -> int:
    m = re.search(r"(?:到|为|至|replicas?\s*=?\s*|to\s+)(\d+)", message, flags=re.IGNORECASE)
    if m:
        return int(m.group(1))
    m2 = re.search(r"(\d+)\s*(?:个)?副本", message)
    if m2:
        return int(m2.group(1))
    return 2


def _infer_write_action(message: str, ns: str, workload: str) -> dict:
    low = (message or "").lower()
    if any(h in low for h in _SCALE_HINTS):
        return {
            "tool": "k8s.scale_deployment",
            "args": {
                "namespace": ns,
                "name": workload or "app",
                "replicas": _extract_replicas(message),
            },
            "risk_level": "high",
        }
    if any(h in low for h in _RESTART_HINTS):
        return {
            "tool": "k8s.restart_deployment",
            "args": {
                "namespace": ns,
                "name": workload or "app",
            },
            "risk_level": "high",
        }
    return {
        "tool": "k8s.restart_deployment",
        "args": {
            "namespace": ns,
            "name": workload or "app",
        },
        "risk_level": "high",
    }


def run(state: dict, config: RunnableConfig) -> dict:
    intent = (state.get("intent") or {}).get("type") or "query"
    entities = state.get("entities") or {}
    message = state.get("message") or ""
    ns = entities.get("namespace") or (state.get("context") or {}).get("namespace") or "default"
    workload = entities.get("workload") or ""

    plan: list[dict] = [
        {"step": 1, "action": "rag.search", "args": {"query": message}}
    ]

    if intent == "observe":
        plan.append(
            {
                "step": 2,
                "action": "k8s.list_pods",
                "args": {"namespace": ns},
                "status": "pending_tool_runner",
            }
        )
        plan.append(
            {
                "step": 3,
                "action": "k8s.get_events",
                "args": {"namespace": ns, "workload": workload},
                "status": "pending_tool_runner",
            }
        )
    elif intent in {"diagnose", "explain"}:
        plan.append(
            {
                "step": 2,
                "action": "k8s.list_pods",
                "args": {"namespace": ns},
                "status": "pending_tool_runner",
            }
        )
        plan.append(
            {
                "step": 3,
                "action": "k8s.get_events",
                "args": {"namespace": ns, "workload": workload},
                "status": "pending_tool_runner",
            }
        )
        plan.append(
            {
                "step": 4,
                "action": "k8s.get_logs",
                "args": {"namespace": ns, "workload": workload, "previous": True},
                "status": "pending_tool_runner",
            }
        )
        plan.append(
            {
                "step": 5,
                "action": "prom.query_pod_metrics",
                "args": {"namespace": ns, "workload": workload, "window_minutes": 15},
                "status": "pending_tool_runner",
            }
        )
        if any(h in message.lower() for h in _HTTP_HINTS):
            plan.append(
                {
                    "step": 6,
                    "action": "prom.query_http_error_rate",
                    "args": {"namespace": ns, "service": workload, "window_minutes": 15},
                    "status": "pending_tool_runner",
                }
            )
    elif intent == "mutate":
        write_spec = _infer_write_action(message, ns, workload)
        plan.append(
            {
                "step": 2,
                "action": "k8s.get_deployment",
                "args": {"namespace": ns, "name": write_spec["args"]["name"]},
                "status": "pending_tool_runner",
            }
        )
        plan.append(
            {
                "step": 3,
                "action": "approval.request",
                "args": write_spec,
                "status": "pending",
            }
        )
    elif intent == "generate":
        plan.append({"step": 2, "action": "yaml.generate", "args": {}, "status": "llm"})

    return {
        "plan": plan,
        "tool_rounds": 0,
        "need_more_tools": False,
        "node_trace": append_trace(state, "planner", f"{len(plan)} steps intent={intent}"),
    }
