from __future__ import annotations

from markdown_it.token import Token

from depicdocs import DocumentSegmenter, segment_document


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
