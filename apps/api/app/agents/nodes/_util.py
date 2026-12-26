"""Helpers shared by agent nodes."""

from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.runnables import RunnableConfig


def cfg_get(config: RunnableConfig | None, key: str, default: Any = None) -> Any:
    if not config:
        return default
    return (config.get("configurable") or {}).get(key, default)


def append_trace(state: dict, node: str, detail: str = "") -> list[dict]:
    trace = list(state.get("node_trace") or [])
    trace.append({"node": node, "detail": detail})
    return trace


def parse_json_object(text: str) -> dict[str, Any]:
    text = text.strip()
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            return {}
    return {}
