"""Hybrid retrieval: vector + full-text → RRF → rerank."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.rag.embeddings import embed_texts, rerank


@dataclass
class Citation:
    chunk_id: str
    document_id: str
    title: str
    source: str
    uri: str
    heading: str | None
    content: str
    score: float


def _rrf_fuse(
    ranked_lists: list[list[str]],
    *,
    k: int = 60,
) -> list[str]:
    scores: dict[str, float] = {}
    for ranked in ranked_lists:
        for rank, cid in enumerate(ranked):
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank + 1)
    return [cid for cid, _ in sorted(scores.items(), key=lambda x: x[1], reverse=True)]


def hybrid_search(db: Session, query: str) -> list[Citation]:
    settings = get_settings()
    recall_k = settings.rag_recall_k
    top_k = settings.rag_top_k

    qvec = embed_texts([query])[0]
    # pgvector binds as string literal via casting
    vec_literal = "[" + ",".join(f"{x:.8f}" for x in qvec) + "]"

    vector_rows = db.execute(
        text(
            """
            SELECT id
            FROM knowledge_chunks
            ORDER BY embedding <=> CAST(:vec AS vector)
            LIMIT :lim
            """
        ),
        {"vec": vec_literal, "lim": recall_k},
    ).fetchall()
    vector_ids = [r[0] for r in vector_rows]

    # simple FTS; Chinese still benefits from token overlap via simple config + later rerank
    fts_rows = db.execute(
        text(
            """
            SELECT id
            FROM knowledge_chunks
            WHERE content_tsv @@ plainto_tsquery('simple', :q)
            ORDER BY ts_rank_cd(content_tsv, plainto_tsquery('simple', :q)) DESC
            LIMIT :lim
            """
        ),
        {"q": query, "lim": recall_k},
    ).fetchall()
    fts_ids = [r[0] for r in fts_rows]

    # fallback: ILIKE keyword if FTS empty (common for CJK short queries)
    if not fts_ids:
        like_rows = db.execute(
            text(
                """
                SELECT id
                FROM knowledge_chunks
                WHERE content ILIKE :pat
                LIMIT :lim
                """
            ),
            {"pat": f"%{query[:80]}%", "lim": recall_k},
        ).fetchall()
        fts_ids = [r[0] for r in like_rows]

    fused_ids = _rrf_fuse([vector_ids, fts_ids])[:recall_k]
    if not fused_ids:
        return []

    detail_rows = db.execute(
        text(
            """
            SELECT c.id, c.document_id, c.content, c.heading,
                   d.title, d.source, d.uri
            FROM knowledge_chunks c
            JOIN knowledge_documents d ON d.id = c.document_id
            WHERE c.id IN :ids
            """
        ).bindparams(bindparam("ids", expanding=True)),
        {"ids": tuple(fused_ids)},
    ).fetchall()
    by_id = {r[0]: r for r in detail_rows}
    ordered = [by_id[i] for i in fused_ids if i in by_id]
    docs = [r[2] for r in ordered]

    try:
        ranked = rerank(query, docs, top_n=top_k)
        picked = [(ordered[i], score) for i, score in ranked if i < len(ordered)]
    except Exception:
        # degrade: take fused order
        picked = [(row, 0.0) for row in ordered[:top_k]]

    citations: list[Citation] = []
    for row, score in picked[:top_k]:
        citations.append(
            Citation(
                chunk_id=row[0],
                document_id=row[1],
                content=row[2],
                heading=row[3],
                title=row[4],
                source=row[5],
                uri=row[6],
                score=float(score),
            )
        )
    return citations
