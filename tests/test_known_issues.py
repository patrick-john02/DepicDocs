import pytest

from depicdocs import DepicPipeline, parse_html_table, parse_markdown_table, segment_document


@pytest.mark.xfail(reason="C8: Shifted-grid header attribution, M1", raises=AssertionError)
def test_markdown_sparse_shifted_grid_healing():
    md = (
        "| Soil pH | Crop | Col3 | Col4 | Col5 | Col6 | Col7 |"
        " Col8 | Col9 | Col10 | Col11 | Col12 | Col13 | Col14 |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| Relative Yield | | | | | | | | 4.7 | 5.0 | 5.7 | 6.8 | 7.5 | |\n"
        "| | | | | | | | | 34 | 73 | 83 | 100 | 85 | Corn |\n"
        "| 68 | 78 | 89 | 100 | 99 | Wheat | | | | | | | | |\n"
        "| 65 | 79 | 80 | 100 | 93 | Soybeans | | | | | | | | |\n"
        "| 77 | 93 | 99 | 98 | 100 | Oats | | | | | | | | |\n"
        "| Barley | 0 | 23 | 80 | 95 | 100 | | | | | | | | |\n"
        "| Alfalfa | 2 | 9 | 42 | 100 | 100 | | | | | | | | |\n"
        "| Timothy (grass) | 31 | 47 | 66 | 100 | 95 | | | | | | | | |\n"
    )
    table = parse_markdown_table(md)
    assert table is not None
    assert table.headers[0] == "Crop"
    assert all(
        ph in header
        for ph, header in zip(("4.7", "5.0", "5.7", "6.8", "7.5"), table.headers[1:], strict=True)
    )
    assert table.rows[0][0] == "Corn"


@pytest.mark.xfail(reason="C8: Multi-level header attribution, M1", raises=AssertionError)
def test_markdown_multi_header_healing():
    md = """
| Column_1 | **Soil pH** | Column_3 |
| --- | --- | --- |
| **Crop** | **5.7** | **6.8** |
| Corn | 83 | 100 |
| Wheat | 89 | 100 |
"""
    table = parse_markdown_table(md)
    assert table is not None
    assert "Soil pH" in table.headers[2] and "6.8" in table.headers[2]


@pytest.mark.xfail(reason="C7: Legitimate Total rows are filtered, M1", raises=AssertionError)
def test_total_row_is_data():
    table = parse_markdown_table("| Item | Value |\n|---|---|\n| Total | |\n| A | 1 |")
    assert table is not None
    assert ["Total", ""] in table.rows


@pytest.mark.xfail(reason="C6: Sparse repair compacts interior blanks, M1", raises=AssertionError)
def test_sparse_grid_preserves_column_positions():
    table = parse_markdown_table(
        "| Item | Quantity | Cost | Col4 | Col5 | Col6 | Col7 |\n"
        "|---|---|---|---|---|---|---|\n"
        "| Alpha | | 9 | | | | |\n"
        "| Beta | 2 | 8 | | | | |\n"
        "| Gamma | 3 | 7 | | | | |"
    )
    assert table is not None
    # The generic columns collapse in today's sparse alignment heuristic.
    assert table.headers == ["Item", "Quantity", "Cost"]
    assert table.rows[0] == ["Alpha", "", "9"]


@pytest.mark.xfail(reason="C4: HTML cell spans are ignored, M1", raises=AssertionError)
def test_html_respects_rowspan_and_colspan():
    table = parse_html_table(
        "<table><tr><th>Item</th><th colspan='2'>Counts</th></tr>"
        "<tr><td rowspan='2'>Alpha</td><td>1</td><td>2</td></tr>"
        "<tr><td>3</td><td>4</td></tr></table>"
    )
    assert table is not None
    assert table.headers == ["Item", "Counts", "Counts"]
    assert table.rows[1] == ["Alpha", "3", "4"]


@pytest.mark.xfail(reason="C1: Blockquote tables remain text, M3", raises=AssertionError)
def test_segmenter_recognizes_quoted_table():
    assert any(segment.type == "table" for segment in segment_document("> | A |\n> |---|\n> | 1 |"))


@pytest.mark.xfail(reason="C2: Oversized paragraph is not split, M3", raises=AssertionError)
def test_chunk_size_applies_to_long_paragraph():
    chunks = DepicPipeline(chunk_size=1000).process("x" * 3000)
    assert chunks and all(len(chunk.content) <= 1000 for chunk in chunks)
