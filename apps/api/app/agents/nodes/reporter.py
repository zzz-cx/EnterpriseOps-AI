"""Reporter node — structured diagnosis / summary output."""


async def run(state: dict) -> dict:
    return {**state, "final_report": state.get("final_report") or "Not implemented"}
