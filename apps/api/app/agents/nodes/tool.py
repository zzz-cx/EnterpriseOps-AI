"""Tool calling node — delegates to Go tool-runner (Phase 3)."""


async def run(state: dict) -> dict:
    return {**state, "observations": state.get("observations", [])}
