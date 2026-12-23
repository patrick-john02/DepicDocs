from concurrent.futures import ThreadPoolExecutor

from depicdocs.frontends.markdown import table_from_markdown
from depicdocs.tables.markdown_parser import MarkdownTableParser, parse_markdown_table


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
    legacy = parse_markdown_table(source)
    assert legacy is not None
    assert legacy.headers == ["B"]
    assert legacy.rows == [["1"], ["2"]]


def test_legacy_parser_customization_is_local():
    custom = MarkdownTableParser()
    custom.md.disable("table")
    source = "| A |\n|---|\n| 1 |"
    assert custom.parse(source) is None
    assert parse_markdown_table(source) is not None
