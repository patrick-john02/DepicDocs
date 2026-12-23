from __future__ import annotations

from pathlib import Path

import pytest

from depicdocs import DepicPipeline, linearize_document, segment_document

try:
    import pymupdf4llm

    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False


@pytest.mark.skipif(not HAS_PYMUPDF, reason="pymupdf4llm is required for real PDF integration test")
def test_real_pdf_pipeline_integration():
    pdf_path = Path(__file__).parents[1] / "samples" / "pH-Soil-Health-Guide_0.pdf"
    if not pdf_path.exists():
        pdf_path = Path(__file__).parents[1] / "pH-Soil-Health-Guide_0.pdf"

    assert pdf_path.exists(), f"Sample PDF not found at {pdf_path}"

    # Extract Markdown from actual PDF file
    markdown_text = pymupdf4llm.to_markdown(str(pdf_path))
    assert len(markdown_text) > 500

    # 1. Segment real document
    segments = segment_document(markdown_text)
    table_segments = [s for s in segments if s.type in ("table", "html_table")]
    assert len(table_segments) >= 2

    # 2. Linearize real document in-place
    linearized = linearize_document(markdown_text)
    assert "[Columns:" in linearized
    assert "Corn" in linearized
    assert "Alfalfa" in linearized
    assert "34" in linearized

    # 3. Process into complete RAG chunks
    pipeline = DepicPipeline(chunk_size=1000, chunk_overlap=200)
    chunks = pipeline.process(markdown_text)
    assert len(chunks) >= 5

    table_chunks = [c for c in chunks if c.chunk_type == "table"]
    assert len(table_chunks) >= 2
    assert "Crop" in table_chunks[0].content or "Relative Yield" in table_chunks[0].content

    # 4. Convert directly to LangChain documents
    langchain_docs = pipeline.process_to_langchain(markdown_text)
    assert len(langchain_docs) == len(chunks)
    assert any("4.7:" in doc.page_content for doc in langchain_docs)
