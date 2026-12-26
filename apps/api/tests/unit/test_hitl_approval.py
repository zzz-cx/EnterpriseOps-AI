"""Unit tests for HITL approval interrupt/resume, Redis ticket issuance, and hash parity with Go."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from langgraph.checkpoint.memory import MemorySaver

from app.agents.graph import build_graph
from app.agents.nodes import intent as intent_node
from app.agents.nodes import planner as planner_node
from app.agents.nodes import reporter as reporter_node
from app.agents.nodes import retriever as retriever_node
from app.agents.nodes import tool as tool_node
from app.agents.nodes import execution as execution_node
from app.agents.runner import extract_interrupt_payload, resume_ops_agent, run_ops_agent
from app.models.approval import ApprovalRecord
from app.services.approvals import TICKET_KEY_PREFIX, canonical_args_sha256, issue_one_time_ticket


def test_canonical_args_sha256_matches_go() -> None:
    # Matches Go auth.CanonicalArgsSHA256("k8s.restart_deployment", {"namespace":"ops-lab","name":"payment"})
    # Verified in Go test output: 3052e6143392665dff8b1ee695c66f2e086039ea62a641061a625d65b14915cb
    digest = canonical_args_sha256(
        "k8s.restart_deployment",
        {"namespace": "ops-lab", "name": "payment"},
    )
    assert digest == "3052e6143392665dff8b1ee695c66f2e086039ea62a641061a625d65b14915cb"


def test_issue_one_time_ticket_stores_ttl_payload() -> None:
    stored: dict[str, tuple[str, int]] = {}

    class FakeRedis:
        def set(self, key: str, value: str, ex: int) -> bool:
            stored[key] = (value, ex)
            return True

    rec = ApprovalRecord(
        id="appr_test1",
        session_id="sess_1",
        trace_id="trace_1",
        thread_id="sess_1:trace_1",
        tool="k8s.scale_deployment",
        namespace="ops-lab",
        args_json={"namespace": "ops-lab", "name": "payment", "replicas": 4},
        args_sha256=canonical_args_sha256(
            "k8s.scale_deployment",
            {"namespace": "ops-lab", "name": "payment", "replicas": 4},
        ),
        risk_level="high",
        status="pending",
        requester="sre",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
    )

    ticket, exp = issue_one_time_ticket(rec, approver="lead-sre", redis_client=FakeRedis())
    assert len(ticket) >= 32
    assert exp > 0
    key = TICKET_KEY_PREFIX + ticket
    assert key in stored
    raw, ttl = stored[key]
    assert ttl > 0
    payload = json.loads(raw)
    assert payload["approval_id"] == "appr_test1"
    assert payload["tool"] == "k8s.scale_deployment"
    assert payload["args_sha256"] == rec.args_sha256
    assert payload["approver"] == "lead-sre"


def test_planner_adds_prometheus_tools_for_diagnose_5xx() -> None:
    out = planner_node.run(
        {
            "intent": {"type": "diagnose", "confidence": 0.95},
            "entities": {"namespace": "ops-lab", "workload": "payment"},
            "message": "为什么 payment 出现大量 503 错误和延迟飙高？",
            "node_trace": [],
        },
        {},
    )
    actions = [s["action"] for s in out["plan"]]
    assert "prom.query_pod_metrics" in actions
    assert "prom.query_http_error_rate" in actions


def test_hitl_interrupt_approve_and_reject_flow(monkeypatch) -> None:
    invoked: list[tuple[str, dict, str | None]] = []

    class FakeLLM:
        def chat(self, messages, role="report", **kwargs):
            if role == "intent":
                return json.dumps(
                    {
                        "type": "mutate",
                        "confidence": 0.96,
                        "entities": {"namespace": "ops-lab", "workload": "payment"},
                    }
                )
            return "已完成扩缩容并复核 ReadyReplicas。"

        def model_for(self, role: str) -> str:
            return f"fake-{role}"

    class FakeRunner:
        def invoke(self, tool, args=None, *, approval_ticket=None, trace_id=None):
            invoked.append((tool, dict(args or {}), approval_ticket))
            if tool == "k8s.scale_deployment":
                return {
                    "ok": True,
                    "tool": tool,
                    "data": {"verified": True, "before_state": {"replicas": 2}, "after_state": {"replicas": 4}},
                    "evidence_ref": "ev_write_1",
                    "latency_ms": 12,
                }
            return {"ok": True, "tool": tool, "data": {"replicas": 2}, "evidence_ref": "ev_read_1", "latency_ms": 5}

    monkeypatch.setattr(intent_node, "get_llm_router", lambda: FakeLLM())
    monkeypatch.setattr(reporter_node, "get_llm_router", lambda: FakeLLM())
    monkeypatch.setattr(tool_node, "get_tool_runner", lambda: FakeRunner())
    monkeypatch.setattr(execution_node, "get_tool_runner", lambda: FakeRunner())

    graph = build_graph(checkpointer=MemorySaver())

    # 1. Start mutate request -> must pause at approval.interrupt() without executing write tool
    state = run_ops_agent(
        db=None,  # type: ignore[arg-type]
        session_id="sess_hitl",
        message="帮我把 payment 扩到 4 副本",
        context={"namespace": "ops-lab"},
        trace_id="trace_hitl_1",
        graph=graph,
    )
    intr = extract_interrupt_payload(state)
    assert intr is not None
    assert intr["tool"] == "k8s.scale_deployment"
    assert intr["args"]["replicas"] == 4
    assert all(call[0] != "k8s.scale_deployment" for call in invoked)

    # 2. Resume with approval + one-time ticket -> executes write tool with ticket
    resumed = resume_ops_agent(
        db=None,  # type: ignore[arg-type]
        thread_id="sess_hitl:trace_hitl_1",
        decision={"approved": True, "approver": "admin", "ticket": "one-time-tk-123"},
        graph=graph,
    )
    assert extract_interrupt_payload(resumed) is None
    write_calls = [c for c in invoked if c[0] == "k8s.scale_deployment"]
    assert len(write_calls) == 1
    assert write_calls[0][2] == "one-time-tk-123"
    assert resumed.get("final_report")

    # 3. Reject path must NOT execute write tool
    invoked.clear()
    state2 = run_ops_agent(
        db=None,  # type: ignore[arg-type]
        session_id="sess_hitl",
        message="重启 payment 服务",
        context={"namespace": "ops-lab"},
        trace_id="trace_hitl_2",
        graph=graph,
    )
    assert extract_interrupt_payload(state2) is not None
    resumed_reject = resume_ops_agent(
        db=None,  # type: ignore[arg-type]
        thread_id="sess_hitl:trace_hitl_2",
        decision={"approved": False, "approver": "admin", "reason": "变更窗口未到"},
        graph=graph,
    )
    assert all(c[0] != "k8s.restart_deployment" for c in invoked)
    assert resumed_reject["approval"]["status"] == "rejected"
