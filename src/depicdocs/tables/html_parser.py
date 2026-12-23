from __future__ import annotations

from collections.abc import Iterator

from depicdocs.frontends.html import table_from_html
from depicdocs.ir import Table
from depicdocs.models import TableData
from depicdocs.tables.normalize.legacy import legacy_normalize


def _normalized_html_table(table: Table) -> TableData | None:
    headers, rows = legacy_normalize(
        table.flat_header_texts(), table.flat_data_rows(), filter_fragments=False
    )
    return TableData(headers, rows, table.source_text.strip()) if headers and rows else None


def _iter_html_table_data(table: Table) -> Iterator[tuple[TableData, int]]:
    pending = [(table, 0)]
    while pending:
        current, depth = pending.pop()
        normalized = _normalized_html_table(current)
        if normalized is not None:
            yield normalized, depth
        pending.extend((child, depth + 1) for child in reversed(current.nested))


class HTMLTableParser:
    def __init__(self, parser_engine: str = "html.parser") -> None:
        self.parser_engine = parser_engine

    def parse(self, html_str: str) -> TableData | None:
        table = table_from_html(html_str, parser_engine=self.parser_engine)
        return _normalized_html_table(table) if table is not None else None


def parse_html_table(html_str: str) -> TableData | None:
    return HTMLTableParser().parse(html_str)
