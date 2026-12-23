from __future__ import annotations

from depicdocs.models import TableData
from depicdocs.tables.formatter import TableFormatter


def test_markdown_table_formatting():
    md = """
| Year | Region | Revenue ($M) | Net Profit ($M) |
| :--- | :--- | :--- | :--- |
| 2024 | APAC | 450 | 140 |
| 2024 | EMEA | 320 | 80 |
"""
    formatter = TableFormatter()
    chunks = formatter.format_chunk(md, metadata={"heading_path": "Financials"})

    assert len(chunks) == 1
    chunk = chunks[0]
    assert chunk.chunk_type == "table"
    assert chunk.metadata["heading_path"] == "Financials"
    assert chunk.metadata["table_columns"] == ["Year", "Region", "Revenue ($M)", "Net Profit ($M)"]
    assert chunk.metadata["row_count"] == 2
    assert chunk.metadata["col_count"] == 4
    assert "Year: 2024 | Region: APAC | Revenue ($M): 450 | Net Profit ($M): 140" in chunk.content
    assert "| Year | Region | Revenue ($M) | Net Profit ($M) |" in chunk.raw_content


def test_html_table_to_markdown_formatting():
    html = """
    <table>
      <thead>
        <tr><th>Product</th><th>Price</th><th>Stock</th></tr>
      </thead>
      <tbody>
        <tr><td>Laptop</td><td>$1200</td><td>15</td></tr>
        <tr><td>Chair</td><td>$150</td><td>4</td></tr>
      </tbody>
    </table>
    """
    formatter = TableFormatter()
    chunks = formatter.format_chunk(html)

    assert len(chunks) == 1
    chunk = chunks[0]
    assert chunk.chunk_type == "table"
    assert chunk.metadata["table_columns"] == ["Product", "Price", "Stock"]
    assert "Product: Laptop | Price: $1200 | Stock: 15" in chunk.content
    assert "| Product | Price | Stock |" in chunk.raw_content
    assert "| Laptop | $1200 | 15 |" in chunk.raw_content


def test_table_row_chunking():
    table_data = TableData(
        headers=["ID", "Name"],
        rows=[[str(i), f"Item_{i}"] for i in range(1, 11)],
        raw_str="",
    )
    formatter = TableFormatter(max_rows_per_chunk=3)
    md_str = formatter.to_markdown(table_data)

    chunks = formatter.format_chunk(md_str)
    assert len(chunks) == 4
    assert chunks[0].metadata["row_count"] == 3
    assert chunks[0].metadata["sub_chunk_index"] == 0
    assert "ID: 1 | Name: Item_1" in chunks[0].content
    assert "ID: 3 | Name: Item_3" in chunks[0].content

    assert chunks[3].metadata["row_count"] == 1
    assert chunks[3].metadata["sub_chunk_index"] == 3
    assert "ID: 10 | Name: Item_10" in chunks[3].content


def test_empty_and_malformed_table_fallback():
    formatter = TableFormatter()
    assert formatter.format_chunk("") == []
    assert formatter.format_chunk("  \n  ") == []

    malformed = "not really a table"
    chunks = formatter.format_chunk(malformed, metadata={"element": "raw"})
    assert len(chunks) == 1
    assert chunks[0].content == "not really a table"
    assert chunks[0].raw_content == "not really a table"
    assert chunks[0].metadata == {"element": "raw", "parse_status": "failed"}
