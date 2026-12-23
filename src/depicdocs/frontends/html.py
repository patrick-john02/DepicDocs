from __future__ import annotations

import re
from dataclasses import replace

from bs4 import BeautifulSoup
from bs4.element import CData, NavigableString, PageElement, Tag

from depicdocs.ir import RawCell, Repair, Table, build_table
from depicdocs.ir.repair import INVALID_SPAN_VALUE, NESTED_TABLE_EXTRACTED

_STAGE = "frontend:html"
_ROW_GROUPS = ("thead", "tbody", "tfoot")
_BREAK_TAGS = frozenset(
    {
        "br",
        "p",
        "div",
        "li",
        "ul",
        "ol",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "hr",
        "blockquote",
        "pre",
    }
)
_SPACE = re.compile(r"\s+")


def table_from_html(source: str, parser_engine: str = "html.parser") -> Table | None:
    """Parse a source's first HTML table into a provisional cell-level IR."""
    table = BeautifulSoup(source.strip(), parser_engine).find("table")
    return _parse_table(table, source) if isinstance(table, Tag) else None


def _row_groups(table: Tag) -> list[tuple[str, list[Tag]]]:
    groups: list[tuple[str, list[Tag]]] = []
    for child in table.find_all(["tr", *_ROW_GROUPS], recursive=False):
        if child.name == "tr":
            if groups and groups[-1][0] == "tr":
                groups[-1][1].append(child)
            else:
                groups.append(("tr", [child]))
        else:
            groups.append((child.name, child.find_all("tr", recursive=False)))
    return groups


def _cell_content(tag: Tag) -> tuple[str, list[Tag]]:
    parts: list[str] = []
    nested: list[Tag] = []
    pending: list[PageElement] = list(reversed(tag.contents))
    while pending:
        node = pending.pop()
        if isinstance(node, Tag):
            if node.name == "table":
                nested.append(node)
                continue
            if node.name in _BREAK_TAGS:
                parts.append(" ")
            pending.extend(reversed(node.contents))
        elif type(node) in (NavigableString, CData):
            parts.append(str(node))
    return _SPACE.sub(" ", "".join(parts)).strip(), nested


def _span(tag: Tag, attr: str, location: tuple[int, int], repairs: list[Repair]) -> int:
    value = tag.get(attr)
    if value is None:
        return 1
    try:
        if not isinstance(value, str):
            raise ValueError
        number = int(value.strip())
        if number > 0 or (number == 0 and attr == "rowspan"):
            return number
    except ValueError:
        pass
    repairs.append(Repair(INVALID_SPAN_VALUE, _STAGE, location, str(value), "1", attr))
    return 1


def _parse_table(table: Tag, source: str) -> Table:
    groups = _row_groups(table)
    explicit_headers = any(name == "thead" for name, _ in groups)
    # The IR stores a leading header band. Keep all data groups in source order.
    ordered = [group for group in groups if group[0] == "thead"]
    ordered.extend(group for group in groups if group[0] != "thead")
    rows: list[list[RawCell]] = []
    group_ends: list[int] = []
    nested: list[Table] = []
    repairs: list[Repair] = []
    header_rows = 0
    has_spans = any(
        cell.has_attr("rowspan") or cell.has_attr("colspan")
        for _, group in ordered
        for row in group
        for cell in row.find_all(["th", "td"], recursive=False)
    )

    for name, group in ordered:
        group_start = len(rows)
        for tag in group:
            header = name == "thead" or (not explicit_headers and not rows and name != "tfoot")
            row: list[RawCell] = []
            for column, cell in enumerate(tag.find_all(["th", "td"], recursive=False)):
                location = (len(rows), column)
                text, child_tables = _cell_content(cell)
                if child_tables:
                    references: list[str] = []
                    for child in child_tables:
                        nested.append(_parse_table(child, str(child)))
                        references.append(f"[nested table {len(nested)}]")
                    before = text
                    text = " ".join(part for part in (text, *references) if part)
                    repairs.append(Repair(NESTED_TABLE_EXTRACTED, _STAGE, location, before, text))
                significant = [
                    node
                    for node in cell.contents
                    if isinstance(node, Tag)
                    or (type(node) in (NavigableString, CData) and str(node).strip())
                ]
                emphasized = (
                    len(significant) == 1
                    and isinstance(significant[0], Tag)
                    and significant[0].name in ("b", "strong")
                )
                row.append(
                    RawCell(
                        text,
                        rowspan=_span(cell, "rowspan", location, repairs),
                        colspan=_span(cell, "colspan", location, repairs),
                        kind="header" if header else "stub" if cell.name == "th" else "data",
                        emphasized=emphasized,
                    )
                )
            if has_spans or (header and row) or any(cell.text for cell in row):
                rows.append(row)
                header_rows += int(header)
        group_ends.extend([len(rows)] * (len(rows) - group_start))

    result = build_table(
        rows,
        header_rows=header_rows,
        source_format="html",
        source_text=source,
        nested=nested,
        row_group_ends=group_ends,
    )
    return replace(result, repairs=tuple(repairs) + result.repairs) if repairs else result
