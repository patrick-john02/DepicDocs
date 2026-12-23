from __future__ import annotations

from depicdocs.frontends.markdown import _legacy_markdown_rows
from depicdocs.models import TableData
from depicdocs.tables.normalize.legacy import legacy_normalize


class MarkdownTableParser:
    def parse(self, table_str: str) -> TableData | None:
        source = table_str.strip()
        headers, rows = legacy_normalize(*_legacy_markdown_rows(source), filter_fragments=True)
        return TableData(headers, rows, source) if headers and rows else None


def parse_markdown_table(table_str: str) -> TableData | None:
    return MarkdownTableParser().parse(table_str)
