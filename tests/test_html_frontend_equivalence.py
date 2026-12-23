from pathlib import Path

import pytest
from hypothesis import given
from property.test_properties import clean_tables, html_table

from depicdocs import segment_document
from depicdocs.frontends.html import table_from_html
from depicdocs.tables.html_parser import HTMLTableParser


class LegacyExtraction(HTMLTableParser):
    def _normalize_grid(self, headers, rows):
        self.extracted = headers, rows
        return headers, rows


def assert_extracts_legacy_rows(source):
    legacy = LegacyExtraction()
    legacy.parse(source)
    actual = table_from_html(source)
    assert actual is not None
    assert (actual.flat_header_texts(), actual.flat_data_rows()) == legacy.extracted


@pytest.mark.parametrize(
    "source",
    [
        segment.raw_text
        for path in sorted((Path(__file__).parent / "fixtures" / "corpus").glob("*.md"))
        if path.stem not in {"html_colspan", "html_rowspan", "html_multi_header", "html_nested"}
        for segment in segment_document(path.read_text(encoding="utf-8"))
        if segment.type == "html_table"
    ],
)
def test_corpus_html_extraction_matches_legacy(source):
    assert_extracts_legacy_rows(source)


@given(clean_tables())
def test_generated_html_extraction_matches_legacy(table):
    assert_extracts_legacy_rows(html_table(*table))
