"""Markdown-aware text chunking for knowledge ingest."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TextChunk:
    content: str
    heading: str | None
    index: int


def chunk_markdown(text: str, *, max_chars: int = 1200, overlap: int = 150) -> list[TextChunk]:
    """Split by headings first, then by size with overlap."""
    sections: list[tuple[str | None, str]] = []
    current_heading: str | None = None
    buf: list[str] = []

    for line in text.splitlines():
        if line.startswith("#"):
            if buf:
                sections.append((current_heading, "\n".join(buf).strip()))
                buf = []
            current_heading = line.lstrip("#").strip() or None
            buf.append(line)
        else:
            buf.append(line)
    if buf:
        sections.append((current_heading, "\n".join(buf).strip()))

    chunks: list[TextChunk] = []
    idx = 0
    for heading, body in sections:
        if not body.strip():
            continue
        if len(body) <= max_chars:
            chunks.append(TextChunk(content=body.strip(), heading=heading, index=idx))
            idx += 1
            continue
        start = 0
        while start < len(body):
            end = min(start + max_chars, len(body))
            piece = body[start:end].strip()
            if piece:
                chunks.append(TextChunk(content=piece, heading=heading, index=idx))
                idx += 1
            if end >= len(body):
                break
            start = max(end - overlap, start + 1)
    return chunks
