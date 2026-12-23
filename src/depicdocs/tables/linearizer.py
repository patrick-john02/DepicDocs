from __future__ import annotations

from depicdocs.models import TableData


class TableLinearizer:
    def __init__(
        self,
        separator: str = " | ",
        kv_separator: str = ": ",
        row_separator: str = "\n",
        skip_empty_cells: bool = True,
        include_header_summary: bool = False,
    ) -> None:
        self.separator = separator
        self.kv_separator = kv_separator
        self.row_separator = row_separator
        self.skip_empty_cells = skip_empty_cells
        self.include_header_summary = include_header_summary

    def linearize_row(self, headers: list[str], row: list[str]) -> str:
        pairs: list[str] = []

        for header, value in zip(headers, row):
            header_clean = header.strip() if header else ""
            value_clean = value.strip() if value else ""

            if self.skip_empty_cells and not value_clean:
                continue

            if header_clean:
                pairs.append(f"{header_clean}{self.kv_separator}{value_clean}")
            elif value_clean:
                pairs.append(value_clean)

        return self.separator.join(pairs)

    def linearize_rows(self, table: TableData | None) -> list[str]:
        if not table or not table.rows:
            return []

        headers = table.headers
        linearized = [self.linearize_row(headers, row) for row in table.rows]
        return [r for r in linearized if r.strip()]

    def linearize(self, table: TableData | None) -> str:
        if not table or not table.rows:
            return ""

        rows = self.linearize_rows(table)
        if not rows:
            return ""

        result = self.row_separator.join(rows)

        if self.include_header_summary and table.headers:
            valid_headers = [h.strip() for h in table.headers if h.strip()]
            if valid_headers:
                header_summary = f"[Columns: {', '.join(valid_headers)}]\n"
                return header_summary + result
        return result


def linearize_table(
    table: TableData | None,
    separator: str = " | ",
    kv_separator: str = ": ",
    row_separator: str = "\n",
    skip_empty_cells: bool = True,
    include_header_summary: bool = True,
) -> str:
    return TableLinearizer(
        separator=separator,
        kv_separator=kv_separator,
        row_separator=row_separator,
        skip_empty_cells=skip_empty_cells,
        include_header_summary=include_header_summary,
    ).linearize(table)
