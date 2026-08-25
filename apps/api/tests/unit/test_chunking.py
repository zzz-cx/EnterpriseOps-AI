from app.rag.chunking import chunk_markdown


def test_chunk_markdown_splits_headings() -> None:
    md = "# Title A\n\npara one\n\n## Title B\n\npara two\n"
    chunks = chunk_markdown(md, max_chars=500)
    assert len(chunks) >= 2
    assert chunks[0].content.startswith("# Title A")
