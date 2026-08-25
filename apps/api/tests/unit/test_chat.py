"""Unit tests for chat message endpoint (LLM + RAG mocked)."""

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
@patch("app.services.chat.retrieve_citations", return_value=[])
@patch("app.services.chat.get_llm_router")
def test_post_message_returns_llm_content(
    mock_get_router: MagicMock,
    _mock_retrieve: MagicMock,
    _mock_ensure: MagicMock,
    _mock_add: MagicMock,
    _mock_list: MagicMock,
) -> None:
    router = MagicMock()
    router.chat.return_value = "证据不足，需要 Pod 事件与日志。"
    router.model_for.return_value = "Qwen/Qwen2.5-14B-Instruct"
    mock_get_router.return_value = router

    resp = client.post(
        "/api/v1/chat/sessions/sess_test/messages",
        json={"content": "为什么 payment Pod 挂了？"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["session_id"] == "sess_test"
    assert data["content"] == "证据不足，需要 Pod 事件与日志。"
    assert data["citations"] == []
    assert data["trace_id"].startswith("trace_")


def test_create_session() -> None:
    with patch("app.services.chat_store.ensure_session"):
        resp = client.post("/api/v1/chat/sessions", json={})
    assert resp.status_code == 200
    assert resp.json()["session_id"].startswith("sess_")
