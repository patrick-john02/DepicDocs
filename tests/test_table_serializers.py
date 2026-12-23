import pytest

from depicdocs.frontends.html import table_from_html
from depicdocs.ir import RawCell, build_table
from depicdocs.tables.serialize import get_serializer, register_serializer


def test_html_serializer_escapes_text_and_slices_rows():
    table = build_table(
        [
            [RawCell('Item <script>x</script>&"', kind="header"), RawCell("Qty", kind="header")],
            [RawCell("A", rowspan=2, kind="stub"), RawCell("1")],
            [RawCell("2")],
        ],
        header_rows=1,
        source_format="synthetic",
        source_text="",
    )
    html = get_serializer("html").serialize(table)
    assert "Item &lt;script&gt;x&lt;/script&gt;&amp;&quot;" in html
    assert '<th scope="row" rowspan="2">A</th>' in html
    sliced = table_from_html(get_serializer("html").serialize(table, rows=slice(1, 2)))
    assert sliced is not None
    assert sliced.flat_data_rows() == [["A", "2"]]
    assert get_serializer("triplet").serialize(table) == "A, Qty = 1\nA, Qty = 2"
    assert get_serializer("column_major").serialize(table) == "Qty: A=1; A=2"


def test_serializers_use_first_column_as_fallback_key():
    table = table_from_html(
        "<table><tr><th>Item</th><th>Qty</th></tr>"
        "<tr><td>A</td><td>1</td></tr><tr><td>B</td><td></td></tr></table>"
    )
    assert table is not None
    assert get_serializer("triplet").serialize(table, rows=slice(0, 1)) == "A, Qty = 1"
    assert get_serializer("column_major").serialize(table) == "Qty: A=1"


def test_registry_rejects_unknown_and_duplicate_names():
    with pytest.raises(ValueError, match="Valid names: .*kv_row"):
        get_serializer("missing")
    default = get_serializer("markdown")
    with pytest.raises(ValueError, match="already registered"):
        register_serializer(default)
    register_serializer(default, replace=True)
    assert get_serializer("markdown") is default
