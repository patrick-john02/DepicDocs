from dataclasses import replace

from hypothesis import given
from hypothesis import strategies as st
from property.test_properties import clean_tables, html_table, markdown_table

from depicdocs.frontends.html import table_from_html
from depicdocs.frontends.markdown import table_from_markdown
from depicdocs.ir import RawCell, build_table
from depicdocs.tables.formatter import TableFormatter
from depicdocs.tables.linearizer import linearize_table
from depicdocs.tables.serialize import get_serializer


@st.composite
def span_layouts(draw):
    height = draw(st.integers(1, 6))
    width = draw(st.integers(1, 6))
    remaining = {(row, col) for row in range(height) for col in range(width)}
    rows = [[] for _ in range(height)]
    while remaining:
        row, col = min(remaining)
        choices = [
            (rs, cs, slots)
            for rs in range(1, min(3, height - row) + 1)
            for cs in range(1, min(3, width - col) + 1)
            if (slots := {(r, c) for r in range(row, row + rs) for c in range(col, col + cs)})
            <= remaining
        ]
        rowspan, colspan, slots = draw(st.sampled_from(choices))
        rows[row].append(RawCell(f"{row},{col}", rowspan, colspan))
        remaining.difference_update(slots)
    return rows, height, width


@given(span_layouts())
def test_p10_grid_has_one_owner_per_slot(layout):
    rows, height, width = layout
    table = build_table(rows, header_rows=0, source_format="synthetic", source_text="")
    assert (table.n_rows, table.n_cols) == (height, width)
    assert not table.repairs
    for row, grid_row in enumerate(table.grid):
        for col, cell in enumerate(grid_row):
            owners = [
                origin
                for origin in table.cells
                if origin.row <= row < origin.row + origin.rowspan
                and origin.col <= col < origin.col + origin.colspan
            ]
            assert owners == [cell]
            assert owners[0] is cell


@given(span_layouts(), st.integers(0, 2))
def test_p10_html_round_trip(layout, header_rows):
    rows, height, _ = layout
    header_rows = min(header_rows, height)
    for row in range(header_rows):
        rows[row] = [replace(cell, kind="header") for cell in rows[row]]
    table = build_table(rows, header_rows=header_rows, source_format="synthetic", source_text="")
    parsed = table_from_html(get_serializer("html").serialize(table))
    assert parsed is not None
    assert parsed.structurally_equal(table)
    flat = table.to_table_data()
    for cell in table.cells:
        assert any(cell.text in header.split(" > ") for header in flat.headers) or any(
            cell.text in row for row in flat.rows
        )


@given(
    clean_tables(),
    st.sampled_from([" | ", ", ", " "]),
    st.sampled_from([": ", "="]),
    st.sampled_from(["\n", ";"]),
    st.booleans(),
    st.booleans(),
)
def test_p13_flat_serializers_match_legacy(
    table, separator, kv_separator, row_separator, skip_empty_cells, include_header_summary
):
    options = dict(
        separator=separator,
        kv_separator=kv_separator,
        row_separator=row_separator,
        skip_empty_cells=skip_empty_cells,
        include_header_summary=include_header_summary,
    )
    for render, parse in ((markdown_table, table_from_markdown), (html_table, table_from_html)):
        ir = parse(render(*table))
        assert ir is not None
        flat = ir.to_table_data()
        assert get_serializer("kv_row").serialize(ir, **options) == linearize_table(flat, **options)
        assert get_serializer("markdown").serialize(ir) == TableFormatter().to_markdown(flat)
