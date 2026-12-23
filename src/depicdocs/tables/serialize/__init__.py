"""Provisional table serializers and named registry."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from html import escape
from typing import Any, Protocol

from depicdocs.ir import Cell, Table
from depicdocs.models import TableData
from depicdocs.tables.linearizer import linearize_table


class TableSerializer(Protocol):
    """Provisional contract for a named serializer."""

    name: str

    def serialize(self, table: Table, *, rows: slice | None = None, **opts: Any) -> str: ...


@dataclass(slots=True)
class _Serializer:
    name: str
    render: Callable[..., str]

    def serialize(self, table: Table, *, rows: slice | None = None, **opts: Any) -> str:
        return self.render(table, rows, **opts)


def _selected_rows(table: Table, rows: slice | None) -> range:
    indices = table.data_rows()
    return indices if rows is None else indices[rows]


def _flat(table: Table, rows: slice | None, legacy_data: TableData | None = None) -> TableData:
    data = table.to_table_data() if legacy_data is None else legacy_data
    return data if rows is None else TableData(data.headers, data.rows[rows], data.raw_str)


def _kv_row(
    table: Table, rows: slice | None, *, _legacy_data: TableData | None = None, **opts: Any
) -> str:
    return linearize_table(_flat(table, rows, _legacy_data), **opts)


def _markdown_from_data(table: TableData) -> str:
    if not table.headers and not table.rows:
        return ""
    header = "| " + " | ".join(table.headers) + " |"
    separator = "| " + " | ".join(["---"] * len(table.headers)) + " |"
    body = [
        "| " + " | ".join(cell.replace("|", "\\|") for cell in row) + " |" for row in table.rows
    ]
    return "\n".join([header, separator, *body])


def _markdown(table: Table, rows: slice | None, *, _legacy_data: TableData | None = None) -> str:
    return _markdown_from_data(_flat(table, rows, _legacy_data))


def _html_cell(cell: Cell, rowspan: int, header: bool) -> str:
    tag = "th" if header or cell.kind == "stub" else "td"
    attrs = ' scope="row"' if cell.kind == "stub" else ""
    if rowspan > 1:
        attrs += f' rowspan="{rowspan}"'
    if cell.colspan > 1:
        attrs += f' colspan="{cell.colspan}"'
    text = escape(cell.text, quote=True)
    if cell.emphasized:
        text = f"<strong>{text}</strong>"
    return f"<{tag}{attrs}>{text}</{tag}>"


def _html(table: Table, rows: slice | None) -> str:
    indices = [*range(table.header_rows), *_selected_rows(table, rows)]
    output = ["<table><thead>"]
    for position, row in enumerate(indices):
        if position == table.header_rows:
            output.append("</thead><tbody>")
        output.append("<tr>")
        for col, cell in enumerate(table.grid[row]):
            if cell is None:
                output.append("<th></th>" if row < table.header_rows else "<td></td>")
            elif cell.col == col and (
                position == 0 or table.grid[indices[position - 1]][col] is not cell
            ):
                rowspan = 1
                while position + rowspan < len(indices):
                    if table.grid[indices[position + rowspan]][col] is not cell:
                        break
                    rowspan += 1
                output.append(_html_cell(cell, rowspan, row < table.header_rows))
        output.append("</tr>")
    if len(indices) == table.header_rows:
        output.append("</thead><tbody>")
    output.append("</tbody></table>")
    return "".join(output)


def _row_values(table: Table, rows: slice | None) -> Iterator[tuple[str, list[tuple[int, str]]]]:
    for row in _selected_rows(table, rows):
        cells = table.grid[row]
        stubs = {cell for cell in cells if cell is not None and cell.kind == "stub" and cell.text}
        key = " > ".join(cell.text for cell in sorted(stubs, key=lambda cell: cell.col))
        if not key and cells and cells[0] is not None:
            key = cells[0].text
        yield (
            key,
            [
                (column, cell.text)
                for column, cell in enumerate(cells)
                if cell is not None and cell.text and (cell not in stubs if stubs else column != 0)
            ],
        )


def _triplet(table: Table, rows: slice | None) -> str:
    return "\n".join(
        f"{key}, {table.column_label(col)} = {value}"
        for key, values in _row_values(table, rows)
        for col, value in values
    )


def _column_major(table: Table, rows: slice | None) -> str:
    columns: dict[int, list[str]] = {}
    for key, values in _row_values(table, rows):
        for col, value in values:
            columns.setdefault(col, []).append(f"{key}={value}")
    return "\n".join(
        f"{table.column_label(col)}: {'; '.join(columns[col])}" for col in sorted(columns)
    )


_KV_ROW = _Serializer("kv_row", _kv_row)
_MARKDOWN = _Serializer("markdown", _markdown)
_SERIALIZERS: dict[str, TableSerializer] = {
    serializer.name: serializer
    for serializer in (
        _KV_ROW,
        _MARKDOWN,
        _Serializer("html", _html),
        _Serializer("triplet", _triplet),
        _Serializer("column_major", _column_major),
    )
}


def get_serializer(name: str) -> TableSerializer:
    """Return a provisional serializer by name."""
    try:
        return _SERIALIZERS[name]
    except KeyError:
        raise ValueError(
            f"Unknown serializer {name!r}. Valid names: {', '.join(sorted(_SERIALIZERS))}"
        ) from None


def register_serializer(s: TableSerializer, *, replace: bool = False) -> None:
    """Register a provisional serializer, optionally replacing its name."""
    if s.name in _SERIALIZERS and not replace:
        raise ValueError(f"Serializer {s.name!r} is already registered")
    _SERIALIZERS[s.name] = s
