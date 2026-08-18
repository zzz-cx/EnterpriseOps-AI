"""RAG retriever node (Phase 1–2)."""


async def run(state: dict) -> dict:
    return {**state, "rag_citations": []}
