from __future__ import annotations

from markdown_it import MarkdownIt

from depicdocs.frontends.markdown import _legacy_markdown_rows
from depicdocs.models import TableData
from depicdocs.tables.normalize.profiles import RepairProfile, check_profile, normalize_grid


class MarkdownTableParser:
    def __init__(self, *, repair_profile: RepairProfile = "conservative") -> None:
        check_profile(repair_profile)
        self.repair_profile = repair_profile
        self._md: MarkdownIt | None = None

    @property
    def md(self) -> MarkdownIt:
        # The default parser is shared. A caller accessing md receives its own
        # parser so that plugins and options stay local to this instance.
        if self._md is None:
            self._md = MarkdownIt("gfm-like", {"linkify": False}).enable("table")
        return self._md

    @md.setter
    def md(self, parser: MarkdownIt) -> None:
        self._md = parser

    def parse(self, table_str: str) -> TableData | None:
        source = table_str.strip()
        extracted = (
            _legacy_markdown_rows(source)
            if self._md is None
            else _legacy_markdown_rows(source, self._md)
        )
        headers, rows, repairs = normalize_grid(
            *extracted, profile=self.repair_profile, filter_fragments=True
        )
        return TableData(headers, rows, source, repairs) if headers and rows else None


def parse_markdown_table(
    table_str: str, *, repair_profile: RepairProfile = "conservative"
) -> TableData | None:
    return MarkdownTableParser(repair_profile=repair_profile).parse(table_str)
