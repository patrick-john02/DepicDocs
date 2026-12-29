from hypothesis import example, given
from hypothesis import strategies as st
from property.test_properties import CELL, html_table, markdown_table

from depicdocs import parse_html_table, parse_markdown_table

LABEL = st.sampled_from(["Total", "Subtotal", "Notes", "Yield", "Rate", "5 kg", "-3", "1,200"])


@st.composite
def parser_tables(draw):
    """Tables with generic headers and blank cells, as PDF extractors produce them."""
    width = draw(st.integers(1, 14))
    named = draw(st.lists(st.booleans(), min_size=width, max_size=width).filter(any))
    generic = draw(st.sampled_from(["Col{}", "Column_{}", ""]))
    headers = [
        f"Field {col}" if is_named else generic.format(col) for col, is_named in enumerate(named, 1)
    ]
    cell = st.one_of(CELL, LABEL, st.just(""))
    row = st.lists(cell, min_size=width, max_size=width)
    return headers, draw(
        st.lists(row, min_size=1, max_size=10).filter(lambda rows: any(map(any, rows)))
    )


SHIFTED = (
    ["Item", "Qty", "Cost", "Col4", "Col5", "Col6", "Col7"],
    [
        ["Desk", "1", "9", "", "", "", ""],
        ["Chair", "", "8", "", "", "", ""],
        ["Total", "", "", "", "", "", ""],
        ["Lamp", "3", "7", "Fragile", "", "", ""],
    ],
)


@given(parser_tables())
@example(SHIFTED)
def test_default_profile_keeps_every_value_in_its_column(table):
    headers, rows = table
    active = [
        col
        for col, header in enumerate(headers)
        if header.startswith("Field") or any(row[col] for row in rows)
    ]
    expected = [[row[col] for col in active] for row in rows if any(row)]
    for parse, render in ((parse_markdown_table, markdown_table), (parse_html_table, html_table)):
        result = parse(render(headers, rows))
        assert result is not None
        assert result.rows == expected
        assert [
            source == label if source else label.startswith("Column_")
            for source, label in zip((headers[col] for col in active), result.headers, strict=True)
        ] == [True] * len(active)


@given(parser_tables())
@example(SHIFTED)
def test_conservative_log_accounts_for_every_dropped_row_and_column(table):
    headers, rows = table
    result = parse_markdown_table(markdown_table(headers, rows))
    assert result is not None
    dropped = [repair.kind for repair in result.repairs]
    assert dropped.count("row_dropped") == len(rows) - result.row_count
    assert dropped.count("column_dropped") == len(headers) - result.col_count
    assert len(dropped) == len(rows) - result.row_count + len(headers) - result.col_count


@given(parser_tables())
@example(SHIFTED)
def test_off_profile_keeps_the_grid_shape(table):
    headers, rows = table
    result = parse_markdown_table(markdown_table(headers, rows), repair_profile="off")
    assert result is not None
    assert (result.rows, result.col_count, result.repairs) == (rows, len(headers), ())
