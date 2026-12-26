"""Unit tests for chat via LangGraph runner (mocked)."""

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.db.session import get_db
from app.main import app


class _FakeDB:
    def commit(self) -> None:
        return None

    def rollback(self) -> None:
        return None


def _override_db():
    yield _FakeDB()


app.dependency_overrides[get_db] = _override_db
client = TestClient(app)


@patch("app.services.chat_store.list_messages", return_value=[])
@patch("app.services.chat_store.add_message")
@patch("app.services.chat_store.ensure_session")
@patch("app.services.chat.run_ops_agent")
def test_post_message_returns_agent_report(
    mock_run: MagicMock,
    _mock_ensure: MagicMock,
    _mock_add: MagicMock,
    _mock_list: MagicMock,
) -> None:
    mock_run.return_value = {
        "final_report": "结论：证据不足，需结合 Pod 事件。[1]",
        "rag_citations": [
            {
                "chunk_id": "chk_1",
                "document_id": "doc_1",
                "title": "crashloopbackoff",
                "source": "kubernetes",
                "uri": "kubernetes/crashloopbackoff.md",
                "heading": "含义",
                "score": 0.9,
                "snippet": "CrashLoopBackOff 表示...",
            }
        ],
        "model": "Qwen/Qwen2.5-14B-Instruct",
        "node_trace": [
            {"node": "intent", "detail": "diagnose"},
            {"node": "reporter", "detail": "done"},
        ],
    }

    resp = client.post(
        "/api/v1/chat/sessions/sess_test/messages",
        json={"content": "为什么 payment Pod 挂了？"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["session_id"] == "sess_test"
    assert "证据不足" in data["content"]
    assert len(data["citations"]) == 1
    assert data["citations"][0]["title"] == "crashloopbackoff"
    assert data["node_trace"][0]["node"] == "intent"
    mock_run.assert_called_once()


def test_create_session() -> None:
    with patch("app.services.chat_store.ensure_session"):
        resp = client.post("/api/v1/chat/sessions", json={})
    assert resp.status_code == 200
    assert resp.json()["session_id"].startswith("sess_")


@patch("app.services.chat_store.list_messages", return_value=[])
@patch("app.services.chat_store.add_message")
@patch("app.services.chat_store.ensure_session")
@patch("app.services.chat.stream_ops_agent")
def test_post_message_stream_emits_sse_events(
    mock_stream: MagicMock,
    _mock_ensure: MagicMock,
    _mock_add: MagicMock,
    _mock_list: MagicMock,
) -> None:
    def fake_stream(*, on_node=None, on_token=None, **kwargs):
        if on_node:
            on_node({"node": "intent", "detail": "chat"}, [{"node": "intent", "detail": "chat"}])
        if on_token:
            on_token("你好，")
            on_token("我是运维助手。")
        return {
            "final_report": "你好，我是运维助手。",
            "rag_citations": [],
            "model": "Qwen/Qwen2.5-14B-Instruct",
            "node_trace": [
                {"node": "intent", "detail": "chat"},
                {"node": "reporter", "detail": "chat"},
            ],
        }

    mock_stream.side_effect = fake_stream
    resp = client.post(
        "/api/v1/chat/sessions/sess_sse/messages/stream",
        json={"content": "你好"},
    )
    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers.get("content-type", "")
    body = resp.text
    assert "event: meta" in body
    assert "event: node" in body
    assert "event: token" in body
    assert "你好，" in body
    assert "event: done" in body
