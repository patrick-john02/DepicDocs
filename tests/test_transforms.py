from __future__ import annotations

from depicdocs.transforms import linearize_document


def test_linearize_document_with_markdown_table():
    doc = """# Financial Overview

Here is the summary paragraph before table.

| Year | Region | Revenue |
| --- | --- | --- |
| 2024 | APAC | $450M |
| 2024 | EMEA | $320M |

Concluding thoughts.
"""
    result = linearize_document(doc)

    assert "# Financial Overview" in result
    assert "Here is the summary paragraph before table." in result
    assert "[Columns: Year, Region, Revenue]" in result
    assert "Year: 2024 | Region: APAC | Revenue: $450M" in result
    assert "Year: 2024 | Region: EMEA | Revenue: $320M" in result
    assert "Concluding thoughts." in result
    assert "| Year | Region | Revenue |" not in result


def test_linearize_document_with_html_table():
    doc = """# Product Catalog

<table>
  <thead><tr><th>Item</th><th>Price</th></tr></thead>
  <tbody>
    <tr><td>Keyboard</td><td>$80</td></tr>
    <tr><td>Mouse</td><td>$25</td></tr>
  </tbody>
</table>

Footer text.
"""
    result = linearize_document(doc)

    assert "# Product Catalog" in result
    assert "[Columns: Item, Price]" in result
    assert "Item: Keyboard | Price: $80" in result
    assert "Item: Mouse | Price: $25" in result
    assert "Footer text." in result
    assert "<table>" not in result


def test_linearize_document_empty():
    assert linearize_document("") == ""
    assert linearize_document("   \n\n  ") == ""


def test_linearize_document_no_tables():
    doc = """# Title

Paragraph one.

Paragraph two.
"""
    result = linearize_document(doc)
    assert "# Title" in result
    assert "Paragraph one." in result
    assert "Paragraph two." in result
