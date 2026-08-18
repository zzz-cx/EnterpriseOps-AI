"""Intent recognition node (Phase 2)."""


async def run(state: dict) -> dict:
    return {**state, "intent": {"type": "query", "confidence": 0.0}}
