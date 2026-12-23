import re
from collections import Counter
from string import ascii_letters

from hypothesis import example, given
from hypothesis import strategies as st

from depicdocs import (
    DepicPipeline,
    TableData,
    TableFormatter,
    parse_html_table,
    parse_markdown_table,
    segment_document,
)

WORD = st.text(alphabet=ascii_letters, min_size=1, max_size=10)
CELL = st.one_of(
    WORD.map(lambda name: f"Value {name}"),
    st.integers(min_value=0, max_value=10_000).map(str),
    st.tuples(st.integers(0, 100), st.integers(0, 99)).map(lambda n: f"{n[0]}.{n[1]:02d}"),
    st.just(""),
)


@st.composite
def clean_tables(draw):
    headers = draw(
        st.lists(WORD.map(lambda name: f"Field {name}"), unique=True, min_size=1, max_size=5)
    )
    row = st.lists(CELL, min_size=len(headers), max_size=len(headers)).filter(any)
    rows = draw(st.lists(row, min_size=1, max_size=30))
    return headers, rows


def markdown_table(headers, rows):
    return TableFormatter().to_markdown(TableData(headers, rows, ""))


def html_table(headers, rows):
    header = "".join(f"<th>{cell}</th>" for cell in headers)
    body = ["<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows]
    return "\n".join(["<table>", f"<tr>{header}</tr>", *body, "</table>"])


@st.composite
def documents(draw):
    headers, rows = draw(clean_tables())
    table = draw(st.sampled_from([markdown_table(headers, rows), html_table(headers, rows)]))
    title, paragraph, code = draw(st.tuples(WORD, WORD, WORD))
    return f"# {title}\n\nParagraph {paragraph}.\n\n{table}\n\n```\n{code}\n```"


@given(documents())
def test_process_is_deterministic(document):
    pipeline = DepicPipeline()
    expected = [chunk.to_dict() for chunk in pipeline.process(document)]
    assert [chunk.to_dict() for chunk in pipeline.process(document)] == expected


@given(documents())
@example("```\nx\n\n\n\ny\n```")
def test_pipeline_produces_no_empty_chunks(document):
    assert all(chunk.content.strip() for chunk in DepicPipeline(chunk_size=1).process(document))


@given(clean_tables())
def test_parsers_preserve_clean_cell_values(table):
    headers, rows = table
    expected = Counter(cell for row in rows for cell in row if cell)
    for parse, render in ((parse_markdown_table, markdown_table), (parse_html_table, html_table)):
        result = parse(render(headers, rows))
        assert result is not None
        assert Counter(cell for row in result.rows for cell in row if cell) == expected


@given(clean_tables())
def test_markdown_html_parity(table):
    headers, rows = table
    markdown = parse_markdown_table(markdown_table(headers, rows))
    html = parse_html_table(html_table(headers, rows))
    assert markdown is not None and html is not None
    assert (markdown.headers, markdown.rows) == (html.headers, html.rows)


@given(clean_tables())
def test_markdown_round_trip_is_idempotent(table):
    original = parse_markdown_table(markdown_table(*table))
    assert original is not None
    round_trip = parse_markdown_table(TableFormatter().to_markdown(original))
    assert round_trip == original


@given(st.sampled_from(["```", "~~~"]), WORD, WORD)
def test_fence_integrity(fence, first, second):
    document = f"{fence}python\n{first}\n\n{second}\n{fence}"
    for chunk in DepicPipeline(chunk_size=1).process(document):
        assert sum(line.startswith(fence) for line in chunk.content.splitlines()) % 2 == 0


@given(documents())
def test_segmentation_preserves_nonblank_source_lines(document):
    segments = segment_document(document, merge_consecutive_text=False)
    preserved = Counter(line for seg in segments for line in seg.raw_text.splitlines())
    source = Counter(line for line in document.splitlines() if line.strip())
    assert source <= preserved


_SEPARATORS = tuple("\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029")
_LINE_BREAK = re.compile(r"\r\n?|\n")


@st.composite
def separator_documents(draw):
    headers, rows = draw(clean_tables())
    table = draw(st.sampled_from([markdown_table(headers, rows), html_table(headers, rows)]))
    separator = draw(st.sampled_from(_SEPARATORS))
    newline = draw(st.sampled_from(("\n", "\r\n")))
    title, first, second = draw(st.tuples(WORD, WORD, WORD))
    lines = [
        f"# {title}",
        "",
        f"Intro {first}{separator}more {second}",
        "",
        *table.split("\n"),
        "",
        f"After {second}.",
    ]
    return newline.join(lines), headers, rows


@given(separator_documents())
def test_p12_segmentation_loses_no_lines(case):
    document, _, _ = case
    segments = segment_document(document, merge_consecutive_text=False)
    preserved = Counter(line for seg in segments for line in _LINE_BREAK.split(seg.raw_text))
    source = Counter(line for line in _LINE_BREAK.split(document) if line.strip())
    assert source <= preserved


@given(separator_documents())
def test_p12_table_values_survive_separator(case):
    document, headers, rows = case
    content = "\n".join(
        chunk.content for chunk in DepicPipeline().process(document) if chunk.chunk_type == "table"
    )
    for row in rows:
        for header, value in zip(headers, row, strict=True):
            if value:
                assert f"{header}: {value}" in content
