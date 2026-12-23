from __future__ import annotations

import re
from collections.abc import Iterator, Sequence

from markdown_it import MarkdownIt
from markdown_it.token import Token

from depicdocs.ir import RawCell, Table, build_table

_MD = MarkdownIt("gfm-like", {"linkify": False}).enable("table")
_WHITESPACE = re.compile(r"\s+")


def table_from_tokens(
    tokens: Sequence[Token], start: int, *, source_text: str = ""
) -> tuple[Table, int]:
    """Build a provisional IR and return the index following the table."""
    if tokens[start].type != "table_open":
        raise ValueError("Expected table_open at the starting token")

    rows: list[list[RawCell]] = []
    row: list[RawCell] = []
    header_rows = 0
    in_header = False
    in_cell = False
    for index in range(start + 1, len(tokens)):
        token = tokens[index]
        match token.type:
            case "thead_open":
                in_header = True
            case "thead_close":
                in_header = False
            case "tr_open":
                row = []
            case "tr_close":
                rows.append(row)
                header_rows += int(in_header)
            case "th_open" | "td_open":
                in_cell = True
            case "th_close" | "td_close":
                in_cell = False
            case "inline" if in_cell:
                text = _WHITESPACE.sub(" ", token.content.replace(r"\|", "|")).strip()
                emphasized = len(text) > 4 and text[:2] in ("**", "__") and text[-2:] == text[:2]
                row.append(
                    RawCell(text, kind="header" if in_header else "data", emphasized=emphasized)
                )
            case "table_close":
                return (
                    build_table(
                        rows,
                        header_rows=header_rows,
                        source_format="markdown",
                        source_text=source_text,
                    ),
                    index + 1,
                )
    raise ValueError("Missing table_close token")


def _iter_markdown_tables(source: str, parser: MarkdownIt = _MD) -> Iterator[Table]:
    tokens = parser.parse(source.strip())
    index = 0
    while index < len(tokens):
        if tokens[index].type == "table_open":
            table, index = table_from_tokens(tokens, index, source_text=source)
            yield table
        else:
            index += 1


def table_from_markdown(source: str) -> Table | None:
    """Parse the first Markdown table into a provisional cell-level IR."""
    return next(_iter_markdown_tables(source), None)


def _legacy_markdown_rows(
    source: str, parser: MarkdownIt = _MD
) -> tuple[list[str], list[list[str]]]:
    # The legacy facade uses the final table's headers and all tables' data rows.
    headers: list[str] = []
    rows: list[list[str]] = []
    for table in _iter_markdown_tables(source, parser):
        headers = table.flat_header_texts()
        rows.extend(table.flat_data_rows())
    return headers, rows
