from __future__ import annotations

from typing import Any

from depicdocs.models import ProcessedChunk, TableData
from depicdocs.tables.html_parser import parse_html_table
from depicdocs.tables.linearizer import linearize_table
from depicdocs.tables.markdown_parser import parse_markdown_table


class TableFormatter:
    def __init__(
        self,
        include_header_summary: bool = True,
        max_rows_per_chunk: int | None = None,
    ) -> None:
        self.include_header_summary = include_header_summary
        self.max_rows_per_chunk = max_rows_per_chunk

    def parse_any_table(self, table_str: str) -> TableData | None:
        stripped = table_str.strip()
        if not stripped:
            return None
        if "<table" in stripped.lower():
            return parse_html_table(stripped)
        return parse_markdown_table(stripped)

    def to_markdown(self, table: TableData) -> str:
        if not table.headers and not table.rows:
            return ""
        headers = table.headers
        header_line = "| " + " | ".join(headers) + " |"
        sep_line = "| " + " | ".join(["---"] * len(headers)) + " |"
        row_lines = [
            "| " + " | ".join(cell.replace("|", "\\|") for cell in row) + " |" for row in table.rows
        ]
        return "\n".join([header_line, sep_line] + row_lines)

    def format_chunk(
        self,
        table_str: str,
        metadata: dict[str, Any] | None = None,
    ) -> list[ProcessedChunk]:
        stripped = table_str.strip()
        if not stripped:
            return []

        table_data = self.parse_any_table(table_str)
        if not table_data or not table_data.rows:
            return [
                ProcessedChunk(
                    chunk_type="table",
                    content=stripped,
                    raw_content=stripped,
                    metadata={**(metadata or {}), "parse_status": "failed"},
                )
            ]

        base_meta = dict(metadata or {})
        base_meta.update(
            {
                "table_columns": table_data.headers,
                "col_count": table_data.col_count,
                "row_count": table_data.row_count,
            }
        )

        if not self.max_rows_per_chunk or table_data.row_count <= self.max_rows_per_chunk:
            linearized = linearize_table(
                table_data,
                include_header_summary=self.include_header_summary,
            )
            raw_md = self.to_markdown(table_data)
            return [
                ProcessedChunk(
                    chunk_type="table",
                    content=linearized,
                    raw_content=raw_md,
                    metadata=base_meta,
                )
            ]

        chunks: list[ProcessedChunk] = []
        rows = table_data.rows
        for start_idx in range(0, len(rows), self.max_rows_per_chunk):
            sub_rows = rows[start_idx : start_idx + self.max_rows_per_chunk]
            sub_table = TableData(
                headers=table_data.headers,
                rows=sub_rows,
                raw_str="",
            )
            sub_linearized = linearize_table(
                sub_table,
                include_header_summary=self.include_header_summary,
            )
            sub_md = self.to_markdown(sub_table)
            sub_meta = dict(base_meta)
            sub_meta["sub_chunk_index"] = len(chunks)
            sub_meta["row_count"] = len(sub_rows)

            chunks.append(
                ProcessedChunk(
                    chunk_type="table",
                    content=sub_linearized,
                    raw_content=sub_md,
                    metadata=sub_meta,
                )
            )

        return chunks


def format_table_chunks(
    table_str: str,
    metadata: dict[str, Any] | None = None,
    include_header_summary: bool = True,
    max_rows_per_chunk: int | None = None,
) -> list[ProcessedChunk]:
    return TableFormatter(
        include_header_summary=include_header_summary,
        max_rows_per_chunk=max_rows_per_chunk,
    ).format_chunk(table_str, metadata=metadata)
