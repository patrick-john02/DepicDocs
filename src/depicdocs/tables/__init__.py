from __future__ import annotations

from depicdocs.tables.formatter import TableFormatter, format_table_chunks
from depicdocs.tables.html_parser import HTMLTableParser, parse_html_table
from depicdocs.tables.linearizer import TableLinearizer, linearize_table
from depicdocs.tables.markdown_parser import MarkdownTableParser, parse_markdown_table

__all__ = [
    "HTMLTableParser",
    "MarkdownTableParser",
    "TableFormatter",
    "TableLinearizer",
    "format_table_chunks",
    "linearize_table",
    "parse_html_table",
    "parse_markdown_table",
]
