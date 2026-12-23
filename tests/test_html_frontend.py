from depicdocs.frontends.html import table_from_html
from depicdocs.ir.repair import INVALID_SPAN_VALUE, NESTED_TABLE_EXTRACTED


def test_html_frontend_preserves_row_groups_and_stubs():
    source = (
        "<table><thead><tr><th>Inventory</th><th>Units</th></tr>"
        "<tr><th>Item</th><th>Qty</th></tr></thead>"
        "<tbody><tr><th>A</th><td>1</td></tr></tbody>"
        "<tfoot><tr><th>Total</th><td>3</td></tr></tfoot>"
        "<tbody><tr><th>B</th><td>2</td></tr></tbody></table>"
    )
    table = table_from_html(source)
    assert table is not None
    assert table.source_text == source
    assert table.flat_header_texts() == ["Inventory > Item", "Units > Qty"]
    assert table.flat_data_rows() == [["A", "1"], ["Total", "3"], ["B", "2"]]
    assert [table.grid[row][0].kind for row in range(2, 5)] == ["stub"] * 3


def test_html_frontend_keeps_legacy_implicit_first_header_and_skips_empty_rows():
    table = table_from_html(
        "<table><tbody><tr><th>Inventory</th><th>Units</th></tr>"
        "<tr><th>Item</th><th>Qty</th></tr><tr><td></td><td> </td></tr>"
        "<tr><td>A</td><td>1</td></tr></tbody></table>"
    )
    assert table is not None
    assert table.header_rows == 1
    assert table.flat_data_rows() == [["Item", "Qty"], ["A", "1"]]


def test_html_frontend_expands_rowspan_zero_within_its_group():
    table = table_from_html(
        "<table><thead><tr><th>Item</th><th>Qty</th></tr></thead>"
        "<tbody><tr><td rowspan='0'>A</td><td colspan='0'>1</td></tr>"
        "<tr><td rowspan='bad'>2</td></tr></tbody>"
        "<tbody><tr><td>B</td><td colspan='-2'>3</td></tr></tbody></table>"
    )
    assert table is not None
    assert table.flat_data_rows() == [["A", "1"], ["A", "2"], ["B", "3"]]
    assert [repair.kind for repair in table.repairs] == [INVALID_SPAN_VALUE] * 3


def test_html_frontend_extracts_nested_table_and_prunes_ignored_text():
    table = table_from_html(
        "<table><tr><th>Outer</th></tr><tr><td><b>Visible</b><!--Hidden-->"
        "<script>bad()</script><style>p{color:red}</style>"
        "<table><tr><th><strong>Item</strong></th></tr>"
        "<tr><td>inner<!--hidden--><script>bad()</script></td></tr></table>"
        "</td></tr></table>"
    )
    assert table is not None
    assert table.flat_data_rows() == [["Visible [nested table 1]"]]
    assert table.nested[0].flat_data_rows() == [["inner"]]
    assert table.nested[0].cells[0].emphasized
    assert [repair.kind for repair in table.repairs] == [NESTED_TABLE_EXTRACTED]
    assert table.repairs[0].location == (1, 0)
    assert table_from_html("plain text") is None
