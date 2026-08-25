"""Unit tests for chat message endpoint (LLM mocked)."""

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_create_session() -> None:
    resp = client.post("/api/v1/chat/sessions", json={})
    assert resp.status_code == 200
    data = resp.json()
    assert data["session_id"].startswith("sess_")


@patch("app.services.chat.get_llm_router")
def test_post_message_returns_llm_content(mock_get_router: MagicMock) -> None:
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
    assert data["model"] == "Qwen/Qwen2.5-14B-Instruct"
    assert data["trace_id"].startswith("trace_")
    assert data["status"] == "ok"
    router.chat.assert_called_once()
