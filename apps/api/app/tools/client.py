"""HTTP client for Go tool-runner."""

from __future__ import annotations

from typing import Any

import httpx

from app.core.config import get_settings


class ToolRunnerClient:
    def __init__(self) -> None:
        settings = get_settings()
        base = settings.tool_runner_http_base.rstrip("/")
        self._base = base
        self._token = settings.tool_runner_shared_token
        self._timeout = float(settings.tool_runner_timeout_sec)

    def _headers(self, trace_id: str | None = None, approval_ticket: str | None = None) -> dict[str, str]:
        headers = {
            "X-Tool-Token": self._token,
            "Content-Type": "application/json",
        }
        if trace_id:
            headers["X-Trace-ID"] = trace_id
        if approval_ticket:
            headers["X-Approval-Ticket"] = approval_ticket
        return headers

    def list_tools(self) -> list[dict[str, Any]]:
        with httpx.Client(timeout=self._timeout, trust_env=False) as client:
            resp = client.get(f"{self._base}/v1/tools", headers=self._headers())
            resp.raise_for_status()
            return list(resp.json().get("tools") or [])

    def invoke(
        self,
        tool: str,
        args: dict[str, Any] | None = None,
        *,
        approval_ticket: str | None = None,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"tool": tool, "args": args or {}}
        if approval_ticket:
            payload["approval_ticket"] = approval_ticket
        if trace_id:
            payload["trace_id"] = trace_id
        with httpx.Client(timeout=self._timeout, trust_env=False) as client:
            resp = client.post(
                f"{self._base}/v1/tools/invoke",
                headers=self._headers(trace_id=trace_id, approval_ticket=approval_ticket),
                json=payload,
            )
            data = resp.json()
            if resp.status_code >= 500:
                resp.raise_for_status()
            return data


_client: ToolRunnerClient | None = None


def get_tool_runner() -> ToolRunnerClient:
    global _client
    if _client is None:
        _client = ToolRunnerClient()
    return _client
