from __future__ import annotations

from importlib.metadata import version

import pytest

from depicdocs import DepicPipeline, linearize_document, segment_document

TABLES = (
    ("Inventory", ("Item", "Units"), (("Canvas", "34"), ("Linen", "17"))),
    ("Dispatch", ("Region", "Boxes"), (("North", "12"), ("South", "28"))),
)


def extract_authored_pdf() -> str:
    """Generate and extract a small, self-authored PDF in memory."""
    pymupdf = pytest.importorskip("pymupdf")
    pymupdf4llm = pytest.importorskip("pymupdf4llm")
    with pymupdf.open() as pdf:
        for title, headers, rows in TABLES:
            page = pdf.new_page()
            page.insert_text((72, 70), title, fontsize=18)
            page.insert_text((72, 99), "Quarterly warehouse report", fontsize=11)
            for row_number, row in enumerate((headers, *rows)):
                top = 130 + 25 * row_number
                for col_number, value in enumerate(row):
                    left = 72 + 125 * col_number
                    page.draw_rect(pymupdf.Rect(left, top, left + 125, top + 25))
                    page.insert_text((left + 8, top + 16), value, fontsize=11)
        with pymupdf.open(stream=pdf.tobytes(), filetype="pdf") as source:
            return pymupdf4llm.to_markdown(source, use_ocr=False)


def test_real_pdf_pipeline_integration():
    pytest.importorskip("langchain_core.documents")
    markdown = extract_authored_pdf()
    segments = segment_document(markdown)
    assert sum(seg.type == "table" for seg in segments) == len(TABLES)

    linearized = linearize_document(markdown)
    pipeline = DepicPipeline()
    chunks = pipeline.process(markdown)
    table_chunks = [chunk for chunk in chunks if chunk.chunk_type == "table"]
    docs = pipeline.process_to_langchain(markdown)

    assert len(table_chunks) == len(TABLES)
    assert len(docs) == len(chunks)
    for chunk, (_, headers, rows) in zip(table_chunks, TABLES, strict=True):
        assert chunk.metadata["table_columns"] == list(headers)
        for row in rows:
            for header, value in zip(headers, row, strict=True):
                evidence = f"{header}: {value}"
                assert evidence in linearized
                assert evidence in chunk.content
                assert any(evidence in doc.page_content for doc in docs)
            assert "| " + " | ".join(row) + " |" in chunk.raw_content


if __name__ == "__main__":
    print(f"<!-- Self-authored PDF extracted with PyMuPDF4LLM {version('pymupdf4llm')}. -->")
    print()
    print("\n".join(line.rstrip() for line in extract_authored_pdf().strip().splitlines()))
