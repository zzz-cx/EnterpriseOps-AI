"""Embedding + Rerank clients (SiliconFlow OpenAI-compatible / rerank API)."""

from __future__ import annotations

import httpx

from app.core.config import get_settings
from app.llm.router import get_llm_router


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    return get_llm_router().embed(texts)


def rerank(query: str, documents: list[str], top_n: int | None = None) -> list[tuple[int, float]]:
    """Return list of (original_index, score) sorted by relevance desc."""
    if not documents:
        return []
    settings = get_settings()
    top_n = top_n or settings.rag_top_k
    url = settings.llm_base_url.rstrip("/") + "/rerank"
    headers = {
        "Authorization": f"Bearer {settings.llm_api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.rerank_model,
        "query": query,
        "documents": documents,
        "top_n": min(top_n, len(documents)),
        "return_documents": False,
    }
    with httpx.Client(timeout=60.0) as client:
        resp = client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    results = data.get("results") or []
    out: list[tuple[int, float]] = []
    for item in results:
        idx = int(item["index"])
        score = float(item.get("relevance_score", item.get("score", 0.0)))
        out.append((idx, score))
    out.sort(key=lambda x: x[1], reverse=True)
    return out
