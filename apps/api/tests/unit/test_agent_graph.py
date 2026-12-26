"""Graph topology & differentiated conditional routing unit tests (no live LLM/K8s)."""

from __future__ import annotations

import json

from langgraph.checkpoint.memory import MemorySaver

from app.agents.graph import build_graph
from app.agents.nodes import intent as intent_node
from app.agents.nodes import reporter as reporter_node
from app.agents.nodes import tool as tool_node
from app.agents.runner import extract_interrupt_payload, run_ops_agent


def test_build_graph_compiles() -> None:
    g = build_graph()
    assert g is not None


def _setup_fakes(monkeypatch, intent_payload: dict | None = None):
    llm_calls: list[str] = []

    class FakeLLM:
        def chat(self, messages, role="report", **kwargs):
            llm_calls.append(role)
            if role == "intent" and intent_payload is not None:
                return json.dumps(intent_payload)
            return "mock reply"

        def model_for(self, role: str) -> str:
            return f"fake-{role}"

    class FakeRunner:
        def invoke(self, tool, args=None, *, approval_ticket=None, trace_id=None):
            return {"ok": True, "tool": tool, "data": {"items": []}, "evidence_ref": "ev_1", "latency_ms": 1}

    monkeypatch.setattr(intent_node, "get_llm_router", lambda: FakeLLM())
    monkeypatch.setattr(reporter_node, "get_llm_router", lambda: FakeLLM())
    monkeypatch.setattr(tool_node, "get_tool_runner", lambda: FakeRunner())
    return llm_calls


def test_chat_fast_path_skips_rag_and_tools(monkeypatch) -> None:
    llm_calls = _setup_fakes(monkeypatch)
    g = build_graph(checkpointer=MemorySaver())
    res = run_ops_agent(db=None, session_id="s1", message="你好", graph=g)  # type: ignore[arg-type]
    nodes = [n["node"] for n in res["node_trace"]]
    assert nodes == ["intent", "reporter"]
    # Fast-path greeting skips intent LLM call; only reporter runs
    assert llm_calls == ["intent"]


def test_query_path_runs_only_rag_and_reporter(monkeypatch) -> None:
    _setup_fakes(monkeypatch, {"type": "query", "confidence": 0.9, "entities": {}})
    g = build_graph(checkpointer=MemorySaver())
    res = run_ops_agent(db=None, session_id="s2", message="解释一下 OOMKilled 原理", graph=g)  # type: ignore[arg-type]
    nodes = [n["node"] for n in res["node_trace"]]
    assert nodes == ["intent", "retriever", "reporter"]


def test_observe_path_skips_rag_and_approval(monkeypatch) -> None:
    _setup_fakes(
        monkeypatch,
        {"type": "observe", "confidence": 0.95, "entities": {"namespace": "kube-system"}},
    )
    g = build_graph(checkpointer=MemorySaver())
    res = run_ops_agent(db=None, session_id="s3", message="查询 kube-system Pod 状态", graph=g)  # type: ignore[arg-type]
    nodes = [n["node"] for n in res["node_trace"]]
    assert nodes == ["intent", "planner", "tool", "reporter"]


def test_diagnose_path_runs_rag_tools_and_reflection(monkeypatch) -> None:
    _setup_fakes(
        monkeypatch,
        {"type": "diagnose", "confidence": 0.95, "entities": {"namespace": "ops-lab", "workload": "payment"}},
    )
    g = build_graph(checkpointer=MemorySaver())
    res = run_ops_agent(db=None, session_id="s4", message="为什么 payment CrashLoopBackOff？", graph=g)  # type: ignore[arg-type]
    nodes = [n["node"] for n in res["node_trace"]]
    assert nodes == ["intent", "planner", "retriever", "tool", "reflection", "reporter"]


def test_mutate_path_pauses_at_approval_without_rag(monkeypatch) -> None:
    _setup_fakes(
        monkeypatch,
        {"type": "mutate", "confidence": 0.95, "entities": {"namespace": "ops-lab", "workload": "frontend"}},
    )
    g = build_graph(checkpointer=MemorySaver())
    res = run_ops_agent(db=None, session_id="s5", message="把 frontend 扩到 3 副本", graph=g)  # type: ignore[arg-type]
    nodes = [n["node"] for n in res["node_trace"]]
    assert nodes == ["intent", "planner", "tool"]
    assert extract_interrupt_payload(res) is not None
