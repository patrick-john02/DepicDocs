import pytest

from depicdocs.ir import RawCell, Table, TableTooLarge, build_table
from depicdocs.ir.repair import SPAN_CLAMPED, SPAN_TRUNCATED_OVERLAP
from depicdocs.models import TableData


def test_builder_clamps_and_does_not_overwrite_a_span():
    table = build_table(
        [[RawCell("A"), RawCell("B", rowspan=99)], [RawCell("C", colspan=3)]],
        header_rows=0,
        source_format="html",
        source_text="",
    )
    assert table.flat_data_rows() == [["A", "B"], ["C", "B"]]
    assert table.grid[0][1] is table.grid[1][1]
    assert [repair.kind for repair in table.repairs] == [SPAN_CLAMPED, SPAN_TRUNCATED_OVERLAP]


def test_builder_rejects_oversize_before_expanding_padding():
    with pytest.raises(TableTooLarge, match="200000"):
        build_table(
            [[RawCell("A", rowspan=300, colspan=1000)], *([[]] * 299)],
            header_rows=0,
            source_format="html",
            source_text="",
        )


def test_builder_keeps_ragged_grid_holes_and_empty_input():
    table = build_table(
        [[RawCell("A"), RawCell("B")], [RawCell("C")]],
        header_rows=0,
        source_format="synthetic",
        source_text="",
    )
    assert table.grid[1][1] is None
    assert table.flat_header_texts() == []
    assert table.flat_data_rows() == [["A", "B"], ["C", ""]]
    empty = build_table([], header_rows=0, source_format="synthetic", source_text="")
    assert empty.grid == ()
    assert empty.n_cols == 0


def test_header_paths_keep_raw_legacy_headers_and_dedupe_semantic_headers():
    table = build_table(
        [
            [RawCell("Inventory", rowspan=2), RawCell("Counts")],
            [RawCell("counts")],
            [RawCell("**Col3**"), RawCell("Units")],
            [RawCell("A"), RawCell("10")],
        ],
        header_rows=3,
        source_format="html",
        source_text=" exact source ",
    )
    assert table.flat_header_texts() == ["Inventory > **Col3**", "Counts > counts > Units"]
    assert table.column_path(0) == ("Inventory",)
    assert table.column_path(1) == ("Counts", "Units")
    assert table.to_table_data() == TableData(
        ["Inventory", "Counts > Units"],
        [["A", "10"]],
        " exact source ",
    )
    synthetic = Table.from_table_data(TableData(["Col3"], [["A"]], ""))
    assert synthetic.flat_header_texts() == ["Col3"]
    assert synthetic.column_label(0) == "Column_1"
    assert synthetic.structurally_equal(
        Table.from_table_data(TableData(["Col3"], [["A"]], "other"))
    )
