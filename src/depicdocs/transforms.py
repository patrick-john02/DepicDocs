from __future__ import annotations

from depicdocs.frontends.html import table_from_html
from depicdocs.ir import TableTooLarge
from depicdocs.segmenter.segmenter import DocumentSegmenter
from depicdocs.tables.html_parser import _iter_html_table_data
from depicdocs.tables.linearizer import linearize_table
from depicdocs.tables.markdown_parser import parse_markdown_table
from depicdocs.tables.normalize.profiles import RepairProfile, check_profile


def linearize_document(
    text: str,
    include_header_summary: bool = True,
    separator: str = " | ",
    kv_separator: str = ": ",
    row_separator: str = "\n",
    skip_empty_cells: bool = True,
    *,
    repair_profile: RepairProfile = "conservative",
) -> str:
    """Linearize tables in place. Use ``DepicPipeline`` to inspect the repairs applied."""
    check_profile(repair_profile)
    if not text or not text.strip():
        return ""

    segmenter = DocumentSegmenter(merge_consecutive_text=False)
    segments = segmenter.segment(text)

    output_blocks: list[str] = []

    for seg in segments:
        if seg.type == "table":
            try:
                table_data = parse_markdown_table(seg.raw_text, repair_profile=repair_profile)
            except TableTooLarge:
                table_data = None
            if table_data and table_data.rows:
                linearized = linearize_table(
                    table_data,
                    separator=separator,
                    kv_separator=kv_separator,
                    row_separator=row_separator,
                    skip_empty_cells=skip_empty_cells,
                    include_header_summary=include_header_summary,
                )
                output_blocks.append(linearized)
            else:
                output_blocks.append(seg.raw_text)

        elif seg.type == "html_table":
            try:
                html = table_from_html(seg.raw_text)
            except TableTooLarge:
                html = None
            rendered = (
                [
                    linearize_table(
                        data,
                        separator=separator,
                        kv_separator=kv_separator,
                        row_separator=row_separator,
                        skip_empty_cells=skip_empty_cells,
                        include_header_summary=include_header_summary,
                    )
                    for data, _ in _iter_html_table_data(html, repair_profile)
                ]
                if html is not None
                else []
            )
            output_blocks.extend(rendered or [seg.raw_text])

        else:
            output_blocks.append(seg.raw_text)

    return "\n\n".join(output_blocks)
