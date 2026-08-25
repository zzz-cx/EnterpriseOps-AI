"""Ingest markdown knowledge files into PostgreSQL + pgvector."""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.rag.chunking import chunk_markdown
from app.rag.embeddings import embed_texts


def default_knowledge_dir() -> Path:
    settings = get_settings()
    if settings.knowledge_dir:
        return Path(settings.knowledge_dir)
    # apps/api/app/rag/ingest.py → parents[4] = repo root
    return Path(__file__).resolve().parents[4] / "data" / "knowledge"


def _checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _source_from_path(path: Path, root: Path) -> str:
    try:
        rel = path.relative_to(root)
        return rel.parts[0] if len(rel.parts) > 1 else "general"
    except ValueError:
        return "general"


def ingest_path(db: Session, root: Path | None = None, *, batch_size: int = 16) -> dict:
    root = root or default_knowledge_dir()
    if not root.exists():
        raise FileNotFoundError(f"knowledge dir not found: {root}")

    files = sorted(root.rglob("*.md"))
    docs_upserted = 0
    chunks_written = 0

    for path in files:
        text = path.read_text(encoding="utf-8")
        checksum = _checksum(text)
        uri = str(path.relative_to(root)).replace("\\", "/")
        title = path.stem.replace("-", " ").replace("_", " ")
        source = _source_from_path(path, root)

        existing = db.scalar(select(KnowledgeDocument).where(KnowledgeDocument.uri == uri))
        if existing and existing.checksum == checksum:
            continue

        if existing:
            db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.document_id == existing.id))
            db.delete(existing)
            db.flush()

        doc_id = f"doc_{uuid.uuid4().hex[:16]}"
        doc = KnowledgeDocument(
            id=doc_id,
            source=source,
            title=title,
            uri=uri,
            checksum=checksum,
            meta={"path": uri},
        )
        db.add(doc)
        db.flush()

        pieces = chunk_markdown(text)
        for i in range(0, len(pieces), batch_size):
            batch = pieces[i : i + batch_size]
            vectors = embed_texts([p.content for p in batch])
            for piece, vec in zip(batch, vectors, strict=True):
                db.add(
                    KnowledgeChunk(
                        id=f"chk_{uuid.uuid4().hex[:16]}",
                        document_id=doc_id,
                        chunk_index=piece.index,
                        content=piece.content,
                        heading=piece.heading,
                        embedding=vec,
                        token_estimate=max(1, len(piece.content) // 4),
                        meta={"heading": piece.heading},
                    )
                )
                chunks_written += 1
        docs_upserted += 1
        db.commit()

    return {
        "knowledge_dir": str(root),
        "files_scanned": len(files),
        "documents_upserted": docs_upserted,
        "chunks_written": chunks_written,
    }
