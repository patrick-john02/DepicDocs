from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from depicdocs.frontends.html import table_from_html
from depicdocs.ir import Table, TableTooLarge
from depicdocs.models import ProcessedChunk, TableData
from depicdocs.tables.html_parser import _iter_html_table_data, parse_html_table
from depicdocs.tables.markdown_parser import parse_markdown_table
from depicdocs.tables.normalize.profiles import RepairProfile, check_profile
from depicdocs.tables.serialize import _KV_ROW, _MARKDOWN, _markdown_from_data, get_serializer


class TableFormatter:
    """Format normalized tables using provisional named search and display serializers.

    The HTML display format renders the normalized flat table in M1a.
    Use the HTML serializer directly on the source IR to render original spans.

    Chunks of a changed table carry ``table_repair_count``. The first chunk also carries
    the records themselves in ``table_repairs``.
    """

    def __init__(
        self,
        include_header_summary: bool = True,
        max_rows_per_chunk: int | None = None,
        *,
        table_format: str = "kv_row",
        display_format: str = "markdown",
        repair_profile: RepairProfile = "conservative",
    ) -> None:
        check_profile(repair_profile)
        self.repair_profile = repair_profile
        self.include_header_summary = include_header_summary
        self.max_rows_per_chunk = max_rows_per_chunk
        self._search_serializer = get_serializer(table_format)
        self._display_serializer = get_serializer(display_format)

    def parse_any_table(self, table_str: str) -> TableData | None:
        stripped = table_str.strip()
        if not stripped:
            return None
        if "<table" in stripped.lower():
            return parse_html_table(stripped, repair_profile=self.repair_profile)
        return parse_markdown_table(stripped, repair_profile=self.repair_profile)

    def to_markdown(self, table: TableData) -> str:
        return _markdown_from_data(table)

    def _tables(self, table_str: str) -> Iterable[tuple[TableData, int]]:
        parse = self.parse_any_table
        if (
            getattr(parse, "__func__", None) is TableFormatter.parse_any_table
            and "<table" in table_str.lower()
        ):
            html = table_from_html(table_str)
            if html is not None:
                yield from _iter_html_table_data(html, self.repair_profile)
        else:
            result = parse(table_str)
            if result is not None and result.rows:
                yield result, 0

    def format_chunk(
        self,
        table_str: str,
        metadata: dict[str, Any] | None = None,
    ) -> list[ProcessedChunk]:
        stripped = table_str.strip()
        if not stripped:
            return []

        status = "failed"
        try:
            tables = list(self._tables(table_str))
            if tables:
                return [
                    chunk
                    for data, depth in tables
                    for chunk in self._format_table(data, depth, metadata)
                ]
        except TableTooLarge:
            status = "too_large"
        return [
            ProcessedChunk(
                chunk_type="table",
                content=stripped,
                raw_content=stripped,
                metadata={**(metadata or {}), "parse_status": status},
            )
        ]

    def _format_table(
        self, data: TableData, depth: int, metadata: dict[str, Any] | None
    ) -> list[ProcessedChunk]:
        table = Table.from_table_data(data)
        base_meta = {
            **(metadata or {}),
            "table_columns": data.headers,
            "col_count": data.col_count,
            "row_count": data.row_count,
        }
        if depth:
            base_meta["table_nesting_depth"] = depth
        repair_log: dict[str, Any] = {}
        if data.repairs:
            base_meta["table_repair_count"] = len(data.repairs)
            repair_log["table_repairs"] = [repair.to_dict() for repair in data.repairs]
        limit = self.max_rows_per_chunk
        if not limit or data.row_count <= limit:
            return [self._render_chunk(table, data, None, {**base_meta, **repair_log})]
        chunks: list[ProcessedChunk] = []
        for start in range(0, data.row_count, limit):
            rows = slice(start, start + limit)
            chunk_meta = {
                **base_meta,
                "sub_chunk_index": len(chunks),
                "row_count": len(range(data.row_count)[rows]),
            }
            if not chunks:
                chunk_meta.update(repair_log)
            chunks.append(self._render_chunk(table, data, rows, chunk_meta))
        return chunks

    def _render_chunk(
        self, table: Table, data: TableData, rows: slice | None, metadata: dict[str, Any]
    ) -> ProcessedChunk:
        if self._search_serializer is _KV_ROW:
            content = _KV_ROW.serialize(
                table,
                rows=rows,
                _legacy_data=data,
                include_header_summary=self.include_header_summary,
            )
        else:
            content = self._search_serializer.serialize(table, rows=rows)
        if self._display_serializer is _MARKDOWN:
            raw = self.to_markdown(
                data if rows is None else TableData(data.headers, data.rows[rows], "")
            )
        else:
            raw = self._display_serializer.serialize(table, rows=rows)
        return ProcessedChunk(
            chunk_type="table", content=content, raw_content=raw, metadata=metadata
        )


def format_table_chunks(
    table_str: str,
    metadata: dict[str, Any] | None = None,
    include_header_summary: bool = True,
    max_rows_per_chunk: int | None = None,
    *,
    repair_profile: RepairProfile = "conservative",
) -> list[ProcessedChunk]:
    return TableFormatter(
        include_header_summary=include_header_summary,
        max_rows_per_chunk=max_rows_per_chunk,
        repair_profile=repair_profile,
    ).format_chunk(table_str, metadata=metadata)
