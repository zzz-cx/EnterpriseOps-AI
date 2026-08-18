"""Approval gate node (Phase 4 HITL)."""


async def run(state: dict) -> dict:
    return {**state, "approval": {"required": False, "status": "n/a"}}
