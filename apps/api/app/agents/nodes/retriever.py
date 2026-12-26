"""RAG retriever node."""

from __future__ import annotations

from langchain_core.runnables import RunnableConfig

from app.agents.nodes._util import append_trace, cfg_get
from app.rag.service import citations_to_json, retrieve_citations


def run(state: dict, config: RunnableConfig) -> dict:
    db = cfg_get(config, "db")
    query = state.get("message") or ""
    if db is None:
        return {
            "rag_citations": [],
            "node_trace": append_trace(state, "retriever", "no_db"),
        }
    citations = retrieve_citations(db, query)
    return {
        "rag_citations": citations_to_json(citations),
        "node_trace": append_trace(state, "retriever", f"{len(citations)} cites"),
    }
