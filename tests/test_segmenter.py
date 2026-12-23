from __future__ import annotations

import pytest
from markdown_it.token import Token

from depicdocs import DepicPipeline, DocumentSegmenter, segment_document


def test_mapless_plugin_token_does_not_duplicate_document():
    segmenter = DocumentSegmenter(merge_consecutive_text=False)

    def add_unmapped_fence(state):
        state.tokens.append(Token("fence", "code", 0))

    segmenter.md.core.ruler.push("unmapped_fence", add_unmapped_fence)
    assert segmenter._get_token_lines(Token("fence", "code", 0), ["Paragraph"]) == (0, 0)
    assert [segment.raw_text for segment in segmenter.segment("Paragraph")] == ["Paragraph"]


def test_empty_document():
    assert segment_document("") == []
    assert segment_document("   \n\n  ") == []


def test_heading_hierarchy_tracking():
    doc = """# Section 1
Text under section 1.

## Subsection 1.1
Text under 1.1.

### Detail 1.1.1
Detail text.

# Section 2
Text under section 2.
"""
    segs = segment_document(doc, merge_consecutive_text=False)
    assert len(segs) == 8
    assert segs[0].metadata["heading_path"] == "Section 1"
    assert segs[1].metadata["heading_path"] == "Section 1"
    assert segs[2].metadata["heading_path"] == "Section 1 > Subsection 1.1"
    assert segs[3].metadata["heading_path"] == "Section 1 > Subsection 1.1"
    assert segs[4].metadata["heading_path"] == "Section 1 > Subsection 1.1 > Detail 1.1.1"
    assert segs[5].metadata["heading_path"] == "Section 1 > Subsection 1.1 > Detail 1.1.1"
    assert segs[6].metadata["heading_path"] == "Section 2"
    assert segs[7].metadata["heading_path"] == "Section 2"


def test_diagram_detection():
    doc = """```mermaid
flowchart TD
A --> B
```

```python
x = 10
```

```PlantUML
@startuml
Alice -> Bob: test
@enduml
```
"""
    segs = segment_document(doc, merge_consecutive_text=False)
    assert len(segs) == 3
    assert segs[0].type == "diagram"
    assert segs[0].metadata["language"] == "mermaid"
    assert segs[1].type == "text"
    assert segs[1].metadata["element"] == "code_block"
    assert segs[2].type == "diagram"
    assert segs[2].metadata["language"] == "plantuml"


def test_markdown_and_html_tables():
    doc = """| A | B |
|---|---|
| 1 | 2 |

<table>
  <thead><tr><th>C</th><th>D</th></tr></thead>
  <tbody><tr><td>3</td><td>4</td></tr></tbody>
</table>
"""
    segs = segment_document(doc, merge_consecutive_text=False)
    assert len(segs) == 2
    assert segs[0].type == "table"
    assert segs[0].metadata["element"] == "table"
    assert segs[1].type == "html_table"
    assert segs[1].metadata["element"] == "html_table"


def test_markdown_and_html_images():
    doc = """![Diagram Image](https://example.com/diag.png)

<img src="https://example.com/logo.svg" alt="Company Logo" />
"""
    segs = segment_document(doc, merge_consecutive_text=False)
    assert len(segs) == 2
    assert segs[0].type == "image"
    assert segs[0].metadata["src"] == "https://example.com/diag.png"
    assert segs[0].metadata["alt"] == "Diagram Image"
    assert segs[1].type == "image"
    assert segs[1].metadata["src"] == "https://example.com/logo.svg"
    assert segs[1].metadata["alt"] == "Company Logo"


def test_consecutive_text_merging():
    doc = """# Header
First paragraph.

Second paragraph.

- Bullet 1
- Bullet 2

| Table |
| --- |
| 1 |

Ending paragraph.
"""
    segs = segment_document(doc, merge_consecutive_text=True)
    assert len(segs) == 3
    assert segs[0].type == "text"
    assert "# Header" in segs[0].raw_text
    assert "Bullet 2" in segs[0].raw_text
    assert segs[1].type == "table"
    assert segs[2].type == "text"
    assert "Ending paragraph." in segs[2].raw_text


def render_html_table(value):
    return f"<table><tr><th>Item</th></tr><tr><td>{value}</td></tr></table>"


def test_html_block_keeps_two_tables_and_surrounding_text_in_order():
    from depicdocs import DepicPipeline

    first = render_html_table("Alpha")
    second = render_html_table("Beta")
    text = f"<div>Before</div>\n{first}\n<p>Between</p>\n{second}\n<p>After</p>"
    segments = segment_document(text, merge_consecutive_text=False)
    assert [seg.type for seg in segments] == [
        "text",
        "html_table",
        "text",
        "html_table",
        "text",
    ]
    assert [(seg.start_line, seg.end_line) for seg in segments] == [
        (1, 1),
        (2, 2),
        (3, 3),
        (4, 4),
        (5, 5),
    ]
    assert [chunk.content for chunk in DepicPipeline().process(text)] == [
        "<div>Before</div>",
        "[Columns: Item]\nItem: Alpha",
        "<p>Between</p>",
        "[Columns: Item]\nItem: Beta",
        "<p>After</p>",
    ]


def test_html_table_restores_rows_across_blank_lines_and_keeps_following_content():
    from depicdocs import DepicPipeline

    text = (
        "<table>\n<tr><th>Item</th></tr>\n<tr><td>Alpha</td></tr>\n\n"
        "<tr><td>Beta</td></tr>\n</table>\n<p>Tail</p>\n\n# Heading"
    )
    segments = segment_document(text, merge_consecutive_text=False)
    assert [(s.type, s.start_line, s.end_line) for s in segments] == [
        ("html_table", 1, 6),
        ("text", 7, 7),
        ("text", 9, 9),
    ]
    chunks = DepicPipeline().process(text)
    assert [chunk.chunk_type for chunk in chunks] == ["table", "text", "text"]
    assert "Item: Alpha" in chunks[0].content
    assert "Item: Beta" in chunks[0].content
    assert "| Alpha |" in chunks[0].raw_content
    assert "| Beta |" in chunks[0].raw_content
    assert chunks[1].content == "<p>Tail</p>"
    assert chunks[2].content == "# Heading"


def test_nested_html_table_and_tag_like_text_do_not_split_outer_table():
    text = (
        '<table data-note="greater > than"><tr><td><!-- </table> -->'
        + render_html_table("Inner")
        + "</td></tr></table><p>Tail</p>"
    )
    segments = segment_document(text, merge_consecutive_text=False)
    assert [seg.type for seg in segments] == ["html_table", "text"]
    assert segments[0].raw_text.endswith("</td></tr></table>")
    assert segments[1].raw_text == "<p>Tail</p>"
    assert all(seg.start_line == seg.end_line == 1 for seg in segments)


def test_unclosed_html_table_keeps_following_markdown():
    text = "<table>\n<tr><td>Alpha</td></tr>\n\n# Heading"
    segments = segment_document(text, merge_consecutive_text=False)
    assert [seg.raw_text for seg in segments] == [
        "<table>\n<tr><td>Alpha</td></tr>",
        "# Heading",
    ]
    assert segments[0].metadata["unclosed_table"] is True
    assert segments[1].metadata["element"] == "heading"


def test_unclosed_html_table_does_not_consume_fenced_table_example():
    text = "<table>\n<tr><td>Alpha</td></tr>\n\n```html\n</table>\n```"
    segments = segment_document(text, merge_consecutive_text=False)
    assert len(segments) == 2
    assert segments[0].metadata["unclosed_table"] is True
    assert segments[1].raw_text == "```html\n</table>\n```"
    assert segments[1].metadata["element"] == "code_block"


def test_html_recovery_preserves_markdown_lines_inside_a_cell():
    text = (
        "<table>\n<tr><th>Item</th></tr>\n<tr><td>First\n\n"
        "**wrapped**\n\ncontinued</td></tr>\n</table>\n\n# After"
    )
    segments = segment_document(text, merge_consecutive_text=False)
    assert [seg.type for seg in segments] == ["html_table", "text"]
    assert "**wrapped**" in segments[0].raw_text
    assert "continued" in segments[0].raw_text
    assert segments[1].raw_text == "# After"


def test_unclosed_tables_do_not_repeat_lookahead(monkeypatch):
    from depicdocs.segmenter.segmenter import _HTMLTableScanner

    feed = _HTMLTableScanner.feed
    calls = 0

    def counted_feed(scanner, line):
        nonlocal calls
        calls += 1
        feed(scanner, line)

    monkeypatch.setattr(_HTMLTableScanner, "feed", counted_feed)
    text = "<table>\n\n" * 40 + "</table>"
    segments = segment_document(text, merge_consecutive_text=False)
    assert len(segments) == 40
    assert all(seg.metadata["unclosed_table"] for seg in segments[:-1])
    assert segments[-1].type == "html_table"
    assert calls <= 4 * len(segments)


_C16_DOCUMENT = "Intro line\x0cpage two text\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\nAfter."


def test_c16_form_feed_preserves_content():
    segments = segment_document(_C16_DOCUMENT)
    assert any(segment.type == "table" and "| 1 | 2 |" in segment.raw_text for segment in segments)
    assert any("page two text" in segment.raw_text for segment in segments)
    assert any("After." in segment.raw_text for segment in segments)


def test_c16_pipeline_keeps_table_after_form_feed():
    chunks = DepicPipeline().process(_C16_DOCUMENT)
    assert any("A: 1 | B: 2" in chunk.content for chunk in chunks)
    assert any(chunk.content == "After." for chunk in chunks)


@pytest.mark.parametrize("separator", tuple("\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029"))
def test_c16_each_separator(separator):
    segments = segment_document(_C16_DOCUMENT.replace("\x0c", separator))
    assert any(f"line{separator}page" in segment.raw_text for segment in segments)
    assert any("| 1 | 2 |" in segment.raw_text for segment in segments)
    assert any("After." in segment.raw_text for segment in segments)


def test_c16_newline_rule_matches_markdown_it():
    from depicdocs.segmenter.segmenter import _LINE_BREAK_RE

    normalize = pytest.importorskip("markdown_it.rules_core.normalize")
    assert normalize.NEWLINES_RE.pattern == _LINE_BREAK_RE.pattern
