import json
import sys
from pathlib import Path

import pytest

from depicdocs import (
    DepicPipeline,
    HTMLTableParser,
    MarkdownTableParser,
    TableFormatter,
    chunk_to_llama_node,
    format_table_chunks,
    linearize_document,
    parse_html_table,
    parse_markdown_table,
)
from depicdocs.cli import main
from depicdocs.tables.normalize.profiles import normalize_grid

FIXTURES = Path(__file__).parent / "fixtures"
HEADERS = ["Item", "Qty", "Cost", "Col4", "Col5", "Col6", "Col7"]
ROWS = [
    ["Desk", "1", "9", "", "", "", ""],
    ["Chair", "2", "8", "", "", "", ""],
    ["Lamp", "3", "7", "Fragile", "", "", ""],
]
MARKDOWN = "\n".join(
    "| " + " | ".join(row) + " |" for row in [HEADERS, ["---"] * len(HEADERS), *ROWS]
)
HTML = "<table>{}</table>".format(
    "".join(
        "<tr>" + "".join(f"<{tag}>{cell}</{tag}>" for cell in row) + "</tr>"
        for tag, row in [("th", HEADERS), *(("td", row) for row in ROWS)]
    )
)
LINEARIZED = (
    "[Columns: Item, Qty, Cost, Col4]\n"
    "Item: Desk | Qty: 1 | Cost: 9\n"
    "Item: Chair | Qty: 2 | Cost: 8\n"
    "Item: Lamp | Qty: 3 | Cost: 7 | Col4: Fragile"
)


@pytest.mark.parametrize("source", [MARKDOWN, HTML], ids=["markdown", "html"])
def test_default_profile_keeps_headers_and_values(source):
    parse = parse_html_table if source is HTML else parse_markdown_table
    table = parse(source)
    assert table is not None
    assert table.headers == HEADERS[:4]
    assert table.rows == [row[:4] for row in ROWS]
    assert linearize_document(source) == LINEARIZED

    (chunk,) = DepicPipeline().process(source)
    assert chunk.content == LINEARIZED
    assert "Fragile" in chunk.raw_content
    assert chunk.metadata["table_repair_count"] == 3
    assert [repair["location"] for repair in chunk.metadata["table_repairs"]] == [
        [0, 4],
        [0, 5],
        [0, 6],
    ]
    json.dumps(chunk.to_dict())


@pytest.mark.parametrize("source", [MARKDOWN, HTML], ids=["markdown", "html"])
def test_aggressive_profile_logs_replaced_headers_and_dropped_values(source):
    (chunk,) = DepicPipeline(repair_profile="aggressive").process(source)
    assert chunk.metadata["table_columns"] == ["Desk", "1", "9"]
    realigned, *dropped = chunk.metadata["table_repairs"]
    assert (realigned["kind"], realigned["after"]) == ("grid_realigned", "Desk | 1 | 9")
    assert [(repair["kind"], repair["before"], repair["location"]) for repair in dropped] == [
        ("value_dropped", "Item", [0, 0]),
        ("value_dropped", "Qty", [0, 1]),
        ("value_dropped", "Cost", [0, 2]),
        ("value_dropped", "Fragile", [3, 3]),
    ]


def test_aggressive_profile_matches_the_output_before_profiles():
    expected = json.loads((FIXTURES / "aggressive_linearized.json").read_text(encoding="utf-8"))
    actual = {
        name: linearize_document(
            (FIXTURES / "corpus" / f"{name}.md").read_text(encoding="utf-8"),
            repair_profile="aggressive",
        )
        for name in expected
    }
    assert actual == expected


def test_aggressive_profile_logs_fragment_rows():
    table = parse_markdown_table(
        "| Item | Value |\n|---|---|\n| Total | |\n| A | 1 |", repair_profile="aggressive"
    )
    assert table is not None
    assert table.rows == [["A", "1"]]
    (repair,) = table.repairs
    assert (repair.kind, repair.location, repair.before) == ("row_dropped", (1, 0), "Total")
    assert repair.detail == "fragment"


def test_only_aggressive_guesses_that_a_plain_row_is_a_header():
    headers, rows = ["Col1", "Col2"], [["Crop", "Yield"], ["Corn", "83"]]
    assert normalize_grid(headers, rows) == (headers, rows, ())
    guessed = normalize_grid(headers, rows, profile="aggressive")
    assert guessed[:2] == (["Crop", "Yield"], [["Corn", "83"]])
    assert [repair.kind for repair in guessed[2]] == ["header_row_merged"]


def test_bold_sub_header_is_merged_and_logged():
    headers, rows, repairs = normalize_grid(
        ["Column_1", "**Soil pH**", "Column_3", "Column_4"],
        [["**Crop**", "**5.7**", "**6.8**", ""], ["Corn", "83", "100", "x"]],
    )
    assert headers == ["Crop", "Soil pH (5.7)", "Soil pH (6.8)", "Column_4"]
    assert rows == [["Corn", "83", "100", "x"]]
    assert [(repair.kind, repair.location) for repair in repairs] == [
        ("header_row_merged", (1, 0)),
        ("header_parent_carried", (0, 2)),
    ]


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("user_id", "user_id"),
        ("net__total_2024", "net__total_2024"),
        ("**Soil  pH**", "Soil pH"),
        ("__Bold__ and _em_", "Bold and em"),
        ("**_both_** `code_name`", "both code_name"),
        ("Column_4", "Column_4"),
    ],
)
def test_header_cleanup_keeps_underscores_inside_names(header, expected):
    headers, _, _ = normalize_grid([header], [["x"]])
    assert headers == [expected]


def test_parent_without_a_sub_label_is_not_carried():
    headers, _, _ = normalize_grid(
        ["Crop", "Col2", "Col3"], [["", "**5.7**", "**6.8**"], ["Corn", "83", "100"]]
    )
    assert headers == ["Crop", "5.7", "6.8"]


def test_only_row_stays_data_when_bold():
    assert normalize_grid(["Item", "Cost"], [["**Desk**", "**9**"]]) == (
        ["Item", "Cost"],
        [["**Desk**", "**9**"]],
        (),
    )


def test_split_table_carries_the_log_once():
    chunks = DepicPipeline(max_table_rows_per_chunk=1).process(MARKDOWN)
    assert [chunk.metadata["table_repair_count"] for chunk in chunks] == [3, 3, 3]
    assert ["table_repairs" in chunk.metadata for chunk in chunks] == [True, False, False]


def test_unchanged_table_has_no_repair_metadata():
    (chunk,) = DepicPipeline().process("| A | B |\n|---|---|\n| 1 | 2 |")
    assert not {"table_repairs", "table_repair_count"} & chunk.metadata.keys()


def test_span_repairs_reach_chunk_metadata():
    source = "<table><tr><th colspan='x'>A</th></tr><tr><td>1</td></tr></table>"
    (chunk,) = DepicPipeline().process(source)
    assert [repair["kind"] for repair in chunk.metadata["table_repairs"]] == ["invalid_span_value"]


def test_repair_metadata_is_not_embedded():
    pytest.importorskip("llama_index.core")
    (chunk,) = DepicPipeline().process(MARKDOWN)
    node = chunk_to_llama_node(chunk)
    assert {"table_repairs", "table_repair_count"} <= set(node.excluded_embed_metadata_keys)


@pytest.mark.parametrize(
    "call",
    [
        lambda: parse_markdown_table("", repair_profile="typo"),
        lambda: parse_html_table("", repair_profile="typo"),
        lambda: MarkdownTableParser(repair_profile="typo"),
        lambda: HTMLTableParser(repair_profile="typo"),
        lambda: TableFormatter(repair_profile="typo"),
        lambda: format_table_chunks("", repair_profile="typo"),
        lambda: linearize_document("", repair_profile="typo"),
        lambda: DepicPipeline(repair_profile="typo"),
        lambda: normalize_grid([], [], profile="typo"),
    ],
)
def test_unknown_profile_is_rejected(call):
    with pytest.raises(ValueError, match="Unknown repair profile 'typo'"):
        call()


@pytest.mark.parametrize("command", ["linearize", "process"])
def test_cli_selects_the_profile(command, tmp_path, monkeypatch, capsys):
    source = tmp_path / "input.md"
    source.write_text(MARKDOWN, encoding="utf-8")
    for options, fragile in (([], True), (["--repair-profile", "aggressive"], False)):
        monkeypatch.setattr(sys, "argv", ["depicdocs", command, str(source), *options])
        main()
        assert ("Col4: Fragile" in capsys.readouterr().out) is fragile
