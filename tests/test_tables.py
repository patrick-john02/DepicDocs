from __future__ import annotations

import pytest
from bs4 import BeautifulSoup

from depicdocs.tables import (
    parse_html_table,
    parse_markdown_table,
)


def test_markdown_table_parsing():
    md = """
| Year | Region | Revenue ($M) | Net Profit ($M) |
| :--- | :--- | :--- | :--- |
| 2024 | APAC | 450 | 140 |
| 2024 | EMEA | 320 | 80 |
"""
    table = parse_markdown_table(md)
    assert table is not None
    assert table.headers == ["Year", "Region", "Revenue ($M)", "Net Profit ($M)"]
    assert table.row_count == 2
    assert table.col_count == 4
    assert table.rows[0] == ["2024", "APAC", "450", "140"]
    assert table.rows[1] == ["2024", "EMEA", "320", "80"]


def test_markdown_ghost_column_pruning():
    md = """
| Item | Price | Column_3 | Column_4 |
| --- | --- | --- | --- |
| Apple | $1.00 | | |
| Orange | $1.50 | | |
"""
    table = parse_markdown_table(md)
    assert table is not None
    assert table.headers == ["Item", "Price"]
    assert table.col_count == 2
    assert table.rows[0] == ["Apple", "$1.00"]


def test_markdown_table_with_escaped_pipes():
    md = """
| Item | Description | Price |
| --- | --- | --- |
| A | Option 1 \\| Option 2 | **$100** |
| B | *Discounted* item | $50 |
"""
    table = parse_markdown_table(md)
    assert table is not None
    assert table.headers == ["Item", "Description", "Price"]
    assert table.rows[0] == ["A", "Option 1 | Option 2", "**$100**"]
    assert table.rows[1] == ["B", "*Discounted* item", "$50"]


def test_markdown_table_uneven_rows():
    md = """
| Col1 | Col2 | Col3 |
| --- | --- | --- |
| Val1 | Val2 |
| ValA | ValB | ValC | ValD |
"""
    table = parse_markdown_table(md)
    assert table is not None
    assert table.col_count == 3
    assert table.rows[0] == ["Val1", "Val2", ""]
    assert table.rows[1] == ["ValA", "ValB", "ValC"]


def test_html_table_parsing_with_thead():
    html = """
    <table>
      <thead>
        <tr><th>SKU</th><th>Item Name</th><th>Stock</th></tr>
      </thead>
      <tbody>
        <tr><td>A101</td><td>Enterprise Server</td><td>14</td></tr>
        <tr><td>B202</td><td>Rack Switch</td><td>32</td></tr>
      </tbody>
    </table>
    """
    table = parse_html_table(html)
    assert table is not None
    assert table.headers == ["SKU", "Item Name", "Stock"]
    assert table.row_count == 2
    assert table.rows[0] == ["A101", "Enterprise Server", "14"]
    assert table.rows[1] == ["B202", "Rack Switch", "32"]


def test_html_table_without_thead():
    html = """
    <table>
      <tr><th>Product</th><th>Price</th></tr>
      <tr><td>Laptop</td><td>$1200</td></tr>
      <tr><td>Mouse</td><td>$25</td></tr>
    </table>
    """
    table = parse_html_table(html)
    assert table is not None
    assert table.headers == ["Product", "Price"]
    assert table.row_count == 2
    assert table.rows[0] == ["Laptop", "$1200"]
    assert table.rows[1] == ["Mouse", "$25"]


def test_empty_inputs():
    assert parse_markdown_table("") is None
    assert parse_markdown_table("   ") is None
    assert parse_html_table("") is None
    assert parse_html_table("<p>No table here</p>") is None


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        ("Line<br>Two", "Line Two"),
        ("Line<br/>Two", "Line Two"),
        ("Net<b>work</b>", "Network"),
        ("<p>A</p><p>B</p>", "A B"),
        ("<ul><li>x</li><li>y</li></ul>", "x y"),
        ("A<!-- hidden -->B", "AB"),
        ("X<script>alert(1)</script>Y", "XY"),
        ("<style>td{}</style>Z", "Z"),
        ("A<hr>B", "A B"),
        ("A<blockquote>B</blockquote>", "A B"),
        ("A<pre>B</pre>", "A B"),
    ],
)
def test_c17_html_cell_text_boundaries(html, expected):
    source = f"<table><tr><th>Item</th></tr><tr><td>{html}</td></tr></table>"
    table = parse_html_table(source)
    assert table is not None
    assert table.rows == [[expected]]
    assert table.raw_str == str(BeautifulSoup(source, "html.parser").table)


def test_c17_html_header_preserves_break():
    table = parse_html_table(
        "<table><thead><tr><th>Unit<br>Price</th></tr></thead>"
        "<tbody><tr><td>10</td></tr></tbody></table>"
    )
    assert table is not None
    assert table.headers == ["Unit Price"]
    assert "<th>Unit<br/>Price</th>" in table.raw_str


def test_c18_html_parser_preserves_all_body_groups_and_footer():
    source = (
        "<table><thead><tr><th>Item</th><th>Qty</th></tr></thead>"
        "<tbody><tr><td>A</td><td>1</td></tr></tbody>"
        "<tbody><tr><td>B</td><td>2</td></tr></tbody>"
        "<tfoot><tr><td>Total</td><td>3</td></tr></tfoot></table>"
    )
    table = parse_html_table(f"  {source}  ")
    assert table is not None
    assert table.raw_str == source
    assert table.rows == [["A", "1"], ["B", "2"], ["Total", "3"]]
