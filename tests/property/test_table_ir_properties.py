from hypothesis import given
from hypothesis import strategies as st

from depicdocs.ir import RawCell, build_table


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
