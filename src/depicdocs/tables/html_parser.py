from __future__ import annotations

from collections.abc import Iterator

from depicdocs.frontends.html import table_from_html
from depicdocs.ir import Table
from depicdocs.models import TableData
from depicdocs.tables.normalize.profiles import RepairProfile, check_profile, normalize_grid


def _normalized_html_table(table: Table, profile: RepairProfile) -> TableData | None:
    headers, rows, repairs = normalize_grid(
        table.flat_header_texts(),
        table.flat_data_rows(),
        profile=profile,
        first_data_row=table.header_rows,
    )
    if not headers or not rows:
        return None
    return TableData(headers, rows, table.source_text.strip(), table.repairs + repairs)


def _iter_html_table_data(table: Table, profile: RepairProfile) -> Iterator[tuple[TableData, int]]:
    pending = [(table, 0)]
    while pending:
        current, depth = pending.pop()
        normalized = _normalized_html_table(current, profile)
        if normalized is not None:
            yield normalized, depth
        pending.extend((child, depth + 1) for child in reversed(current.nested))


class HTMLTableParser:
    def __init__(
        self,
        parser_engine: str = "html.parser",
        *,
        repair_profile: RepairProfile = "conservative",
    ) -> None:
        check_profile(repair_profile)
        self.repair_profile = repair_profile
        self.parser_engine = parser_engine

    def parse(self, html_str: str) -> TableData | None:
        table = table_from_html(html_str, parser_engine=self.parser_engine)
        return _normalized_html_table(table, self.repair_profile) if table is not None else None


def parse_html_table(
    html_str: str, *, repair_profile: RepairProfile = "conservative"
) -> TableData | None:
    return HTMLTableParser(repair_profile=repair_profile).parse(html_str)
