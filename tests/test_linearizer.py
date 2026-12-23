from __future__ import annotations

from depicdocs.models import TableData
from depicdocs.tables.html_parser import parse_html_table
from depicdocs.tables.linearizer import TableLinearizer, linearize_table
from depicdocs.tables.markdown_parser import parse_markdown_table


def test_basic_table_linearization():
    md = """
| Year | Region | Revenue ($M) | Net Profit ($M) |
| :--- | :--- | :--- | :--- |
| 2024 | APAC | 450 | 140 |
| 2024 | EMEA | 320 | 80 |
"""
    table = parse_markdown_table(md)
    assert table is not None

    linearized = linearize_table(table, include_header_summary=False)
    expected = (
        "Year: 2024 | Region: APAC | Revenue ($M): 450 | Net Profit ($M): 140\n"
        "Year: 2024 | Region: EMEA | Revenue ($M): 320 | Net Profit ($M): 80"
    )
    assert linearized == expected


def test_linearize_rows_list():
    table = TableData(
        headers=["Name", "Role"],
        rows=[
            ["Alice", "Admin"],
            ["Bob", "User"],
        ],
        raw_str="",
    )

    linearizer = TableLinearizer()
    rows = linearizer.linearize_rows(table)

    assert len(rows) == 2
    assert rows[0] == "Name: Alice | Role: Admin"
    assert rows[1] == "Name: Bob | Role: User"


def test_linearize_with_empty_and_padded_cells():
    table = TableData(
        headers=["Product", "Category", "Price", "Stock"],
        rows=[
            ["Laptop", "Electronics", "$1200", "15"],
            ["Chair", "Furniture", "", "4"],
            ["Desk", "", "", ""],
        ],
        raw_str="",
    )

    linearized = linearize_table(table, skip_empty_cells=True, include_header_summary=False)
    lines = linearized.split("\n")

    assert lines[0] == "Product: Laptop | Category: Electronics | Price: $1200 | Stock: 15"
    assert lines[1] == "Product: Chair | Category: Furniture | Stock: 4"
    assert lines[2] == "Product: Desk"

    linearized_keep_empty = linearize_table(
        table, skip_empty_cells=False, include_header_summary=False
    )
    lines_keep_empty = linearized_keep_empty.split("\n")
    assert lines_keep_empty[1] == "Product: Chair | Category: Furniture | Price:  | Stock: 4"


def test_linearize_with_header_summary():
    table = TableData(
        headers=["Year", "Quarter", "Growth"],
        rows=[["2024", "Q1", "+12%"]],
        raw_str="",
    )

    linearized = linearize_table(table, include_header_summary=True)
    assert linearized.startswith("[Columns: Year, Quarter, Growth]\n")
    assert "Year: 2024 | Quarter: Q1 | Growth: +12%" in linearized


def test_linearize_custom_delimiters():
    table = TableData(
        headers=["Key", "Val"],
        rows=[
            ["A", "1"],
            ["B", "2"],
        ],
        raw_str="",
    )

    linearizer = TableLinearizer(
        separator="; ",
        kv_separator="=",
        row_separator=" --- ",
    )
    assert linearizer.linearize(table) == "Key=A; Val=1 --- Key=B; Val=2"


def test_linearize_empty_and_none_table():
    assert linearize_table(None) == ""

    empty_table = TableData(headers=[], rows=[], raw_str="")
    assert linearize_table(empty_table) == ""

    table_empty_rows = TableData(headers=["A", "B"], rows=[["", ""], ["  ", ""]], raw_str="")
    assert linearize_table(table_empty_rows, skip_empty_cells=True) == ""


def test_linearize_html_table():
    html = """
    <table>
        <thead>
            <tr><th>Metric</th><th>Score</th></tr>
        </thead>
        <tbody>
            <tr><td>Accuracy</td><td>0.95</td></tr>
            <tr><td>F1-Score</td><td>0.94</td></tr>
        </tbody>
    </table>
    """
    table = parse_html_table(html)
    assert table is not None

    linearized = linearize_table(table, include_header_summary=False)
    expected = "Metric: Accuracy | Score: 0.95\nMetric: F1-Score | Score: 0.94"
    assert linearized == expected
