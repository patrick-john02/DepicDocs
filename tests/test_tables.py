from __future__ import annotations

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
    assert table.headers == ["Relative Yield", "4.7", "5.0", "5.7", "6.8", "7.5"]
    assert table.col_count == 6
    assert table.row_count == 7
    assert table.rows[0] == ["Corn", "34", "73", "83", "100", "85"]
    assert table.rows[1] == ["Wheat", "68", "78", "89", "100", "99"]
    assert table.rows[4] == ["Barley", "0", "23", "80", "95", "100"]
    assert table.rows[5] == ["Alfalfa", "2", "9", "42", "100", "100"]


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
    assert table.headers == ["Crop", "Soil pH (5.7)", "6.8"]
    assert table.row_count == 2
    assert table.rows[0] == ["Corn", "83", "100"]
    assert table.rows[1] == ["Wheat", "89", "100"]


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
