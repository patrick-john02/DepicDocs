from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from hypothesis import given
from property.test_properties import clean_tables, markdown_table

from depicdocs.frontends.markdown import _legacy_markdown_rows, table_from_markdown
from depicdocs.tables.markdown_parser import MarkdownTableParser


class LegacyExtraction(MarkdownTableParser):
    def _normalize_grid(self, headers, rows):
        self.extracted = headers, rows
        return headers, rows


def assert_extracts_legacy_rows(source):
    legacy = LegacyExtraction()
    legacy.parse(source)
    assert _legacy_markdown_rows(source) == getattr(legacy, "extracted", ([], []))


@pytest.mark.parametrize(
    "fixture",
    sorted((Path(__file__).parent / "fixtures" / "corpus").glob("*.md")),
    ids=lambda path: path.stem,
)
def test_corpus_extraction_matches_legacy(fixture):
    assert_extracts_legacy_rows(fixture.read_text(encoding="utf-8"))


@given(clean_tables())
def test_generated_extraction_matches_legacy(table):
    assert_extracts_legacy_rows(markdown_table(*table))


def test_shared_markdown_parser_is_thread_safe():
    sources = [f"| Col{i} | B |\n|---|---|\n| {i} | **Example** |" for i in range(1_600)]
    expected = [table_from_markdown(source) for source in sources]
    with ThreadPoolExecutor(max_workers=8) as pool:
        assert list(pool.map(table_from_markdown, sources)) == expected


def test_new_frontend_returns_only_the_first_table():
    source = "| A |\n|---|\n| 1 |\n\n| B |\n|---|\n| 2 |"
    actual = table_from_markdown(source)
    assert actual is not None
    assert actual.flat_header_texts() == ["A"]
    assert actual.flat_data_rows() == [["1"]]
