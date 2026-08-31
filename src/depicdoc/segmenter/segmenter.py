from __future__ import annotations

import re
from typing import Any

from markdown_it import MarkdownIt
from markdown_it.token import Token

from depicdoc.models import DocumentSegment

DEFAULT_DIAGRAM_LANGUAGES: set[str] = {
    "mermaid",
    "plantuml",
    "puml",
    "d2",
    "dot",
    "graphviz",
    "flowchart",
    "wavedrom",
    "drawio",
    "nomnoml",
}

HTML_TABLE_PATTERN = re.compile(r"<\s*table[^>]*>[\s\S]*?<\s*/\s*table\s*>", re.IGNORECASE)
HTML_IMAGE_PATTERN = re.compile(r"<\s*img\b[^>]*>", re.IGNORECASE)
HTML_IMG_SRC_PATTERN = re.compile(r'src=["\'](.*?)["\']', re.IGNORECASE)
HTML_IMG_ALT_PATTERN = re.compile(r'alt=["\'](.*?)["\']', re.IGNORECASE)


class DocumentSegmenter:
    def __init__(
        self,
        diagram_languages: set[str] | None = None,
        merge_consecutive_text: bool = True,
        track_headings: bool = True,
    ) -> None:
        self.diagram_languages = (
            {lang.lower() for lang in diagram_languages}
            if diagram_languages is not None
            else DEFAULT_DIAGRAM_LANGUAGES
        )
        self.merge_consecutive_text = merge_consecutive_text
        self.track_headings = track_headings
        self.md = MarkdownIt("gfm-like", {"linkify": False}).enable("table")

    def segment(self, text: str) -> list[DocumentSegment]:
        if not text or not text.strip():
            return []

        lines = text.splitlines(keepends=False)
        tokens: list[Token] = self.md.parse(text)

        raw_segments: list[DocumentSegment] = []
        heading_stack: list[tuple[int, str]] = []

        i = 0
        while i < len(tokens):
            token = tokens[i]

            if token.type == "heading_open":
                level = int(token.tag[1]) if len(token.tag) > 1 and token.tag[1].isdigit() else 1
                heading_text = ""
                if i + 1 < len(tokens) and tokens[i + 1].type == "inline":
                    heading_text = tokens[i + 1].content.strip()

                if self.track_headings:
                    while heading_stack and heading_stack[-1][0] >= level:
                        heading_stack.pop()
                    if heading_text:
                        heading_stack.append((level, heading_text))

                start_l, end_l = self._get_token_lines(token, lines)
                segment_text = self._slice_lines(lines, start_l, end_l)

                raw_segments.append(
                    DocumentSegment(
                        type="text",
                        raw_text=segment_text,
                        start_line=start_l + 1,
                        end_line=end_l,
                        metadata={
                            "element": "heading",
                            "level": level,
                            "heading_path": self._current_heading_path(heading_stack),
                        },
                    )
                )
                while i < len(tokens) and tokens[i].type != "heading_close":
                    i += 1
                i += 1
                continue

            if token.type == "fence":
                info = (token.info or "").strip().lower()
                lang = info.split()[0] if info else ""
                start_l, end_l = self._get_token_lines(token, lines)
                segment_text = self._slice_lines(lines, start_l, end_l)

                if lang in self.diagram_languages:
                    seg_type = "diagram"
                    metadata: dict[str, Any] = {
                        "element": "diagram",
                        "language": lang,
                        "heading_path": self._current_heading_path(heading_stack),
                    }
                else:
                    seg_type = "text"
                    metadata = {
                        "element": "code_block",
                        "language": lang,
                        "heading_path": self._current_heading_path(heading_stack),
                    }

                raw_segments.append(
                    DocumentSegment(
                        type=seg_type,
                        raw_text=segment_text,
                        start_line=start_l + 1,
                        end_line=end_l,
                        metadata=metadata,
                    )
                )
                i += 1
                continue

            if token.type == "code_block":
                start_l, end_l = self._get_token_lines(token, lines)
                segment_text = self._slice_lines(lines, start_l, end_l)
                raw_segments.append(
                    DocumentSegment(
                        type="text",
                        raw_text=segment_text,
                        start_line=start_l + 1,
                        end_line=end_l,
                        metadata={
                            "element": "code_block",
                            "language": "",
                            "heading_path": self._current_heading_path(heading_stack),
                        },
                    )
                )
                i += 1
                continue

            if token.type == "table_open":
                start_l, end_l = self._get_token_lines(token, lines)
                segment_text = self._slice_lines(lines, start_l, end_l)
                raw_segments.append(
                    DocumentSegment(
                        type="table",
                        raw_text=segment_text,
                        start_line=start_l + 1,
                        end_line=end_l,
                        metadata={
                            "element": "table",
                            "heading_path": self._current_heading_path(heading_stack),
                        },
                    )
                )
                while i < len(tokens) and tokens[i].type != "table_close":
                    i += 1
                i += 1
                continue

            if token.type == "html_block":
                start_l, end_l = self._get_token_lines(token, lines)
                content = token.content or self._slice_lines(lines, start_l, end_l)

                if HTML_TABLE_PATTERN.search(content):
                    raw_segments.append(
                        DocumentSegment(
                            type="html_table",
                            raw_text=content.strip(),
                            start_line=start_l + 1,
                            end_line=end_l,
                            metadata={
                                "element": "html_table",
                                "heading_path": self._current_heading_path(heading_stack),
                            },
                        )
                    )
                elif HTML_IMAGE_PATTERN.search(content):
                    img_match = HTML_IMAGE_PATTERN.search(content)
                    tag = img_match.group(0) if img_match else ""
                    src_match = HTML_IMG_SRC_PATTERN.search(tag)
                    alt_match = HTML_IMG_ALT_PATTERN.search(tag)
                    raw_segments.append(
                        DocumentSegment(
                            type="image",
                            raw_text=content.strip(),
                            start_line=start_l + 1,
                            end_line=end_l,
                            metadata={
                                "element": "html_image",
                                "src": src_match.group(1) if src_match else "",
                                "alt": alt_match.group(1) if alt_match else "",
                                "heading_path": self._current_heading_path(heading_stack),
                            },
                        )
                    )
                else:
                    raw_segments.append(
                        DocumentSegment(
                            type="text",
                            raw_text=content.strip(),
                            start_line=start_l + 1,
                            end_line=end_l,
                            metadata={
                                "element": "html_block",
                                "heading_path": self._current_heading_path(heading_stack),
                            },
                        )
                    )
                i += 1
                continue

            if token.type == "paragraph_open":
                start_l, end_l = self._get_token_lines(token, lines)
                inline_token = (
                    tokens[i + 1]
                    if i + 1 < len(tokens) and tokens[i + 1].type == "inline"
                    else None
                )

                if (
                    inline_token
                    and inline_token.children
                    and len(inline_token.children) == 1
                    and inline_token.children[0].type == "image"
                ):
                    img_token = inline_token.children[0]
                    src = img_token.attrGet("src") or ""
                    alt = img_token.content or ""
                    segment_text = self._slice_lines(lines, start_l, end_l)
                    raw_segments.append(
                        DocumentSegment(
                            type="image",
                            raw_text=segment_text,
                            start_line=start_l + 1,
                            end_line=end_l,
                            metadata={
                                "element": "markdown_image",
                                "src": src,
                                "alt": alt,
                                "heading_path": self._current_heading_path(heading_stack),
                            },
                        )
                    )
                    while i < len(tokens) and tokens[i].type != "paragraph_close":
                        i += 1
                    i += 1
                    continue

                segment_text = self._slice_lines(lines, start_l, end_l)
                if segment_text.strip():
                    raw_segments.append(
                        DocumentSegment(
                            type="text",
                            raw_text=segment_text,
                            start_line=start_l + 1,
                            end_line=end_l,
                            metadata={
                                "element": "paragraph",
                                "heading_path": self._current_heading_path(heading_stack),
                            },
                        )
                    )
                while i < len(tokens) and tokens[i].type != "paragraph_close":
                    i += 1
                i += 1
                continue

            if token.type in ("bullet_list_open", "ordered_list_open", "blockquote_open"):
                start_l, end_l = self._get_token_lines(token, lines)
                segment_text = self._slice_lines(lines, start_l, end_l)
                elem_name = token.type.replace("_open", "")
                if segment_text.strip():
                    raw_segments.append(
                        DocumentSegment(
                            type="text",
                            raw_text=segment_text,
                            start_line=start_l + 1,
                            end_line=end_l,
                            metadata={
                                "element": elem_name,
                                "heading_path": self._current_heading_path(heading_stack),
                            },
                        )
                    )
                open_type = token.type
                close_type = token.type.replace("_open", "_close")
                depth = 1
                while i + 1 < len(tokens) and depth > 0:
                    i += 1
                    if tokens[i].type == open_type:
                        depth += 1
                    elif tokens[i].type == close_type:
                        depth -= 1
                i += 1
                continue

            if token.type.endswith("_open"):
                start_l, end_l = self._get_token_lines(token, lines)
                segment_text = self._slice_lines(lines, start_l, end_l)
                elem_name = token.type[:-5]
                if segment_text.strip():
                    raw_segments.append(
                        DocumentSegment(
                            type="text",
                            raw_text=segment_text,
                            start_line=start_l + 1,
                            end_line=end_l,
                            metadata={
                                "element": elem_name,
                                "heading_path": self._current_heading_path(heading_stack),
                            },
                        )
                    )
                close_type = token.type[:-5] + "_close"
                depth = 1
                while i + 1 < len(tokens) and depth > 0:
                    i += 1
                    if tokens[i].type == token.type:
                        depth += 1
                    elif tokens[i].type == close_type:
                        depth -= 1
                i += 1
                continue

            if token.map:
                start_l, end_l = self._get_token_lines(token, lines)
                segment_text = self._slice_lines(lines, start_l, end_l)
                if segment_text.strip():
                    raw_segments.append(
                        DocumentSegment(
                            type="text",
                            raw_text=segment_text,
                            start_line=start_l + 1,
                            end_line=end_l,
                            metadata={
                                "element": token.type,
                                "heading_path": self._current_heading_path(heading_stack),
                            },
                        )
                    )

            i += 1

        segments = [s for s in raw_segments if s.raw_text.strip()]

        if self.merge_consecutive_text:
            segments = self._merge_consecutive_text_segments(segments)

        return segments

    def _get_token_lines(self, token: Token, lines: list[str]) -> tuple[int, int]:
        if token.map:
            return token.map[0], token.map[1]
        return 0, len(lines)

    def _slice_lines(self, lines: list[str], start: int, end: int) -> str:
        return "\n".join(lines[start:end])

    def _current_heading_path(self, heading_stack: list[tuple[int, str]]) -> str:
        if not heading_stack:
            return ""
        return " > ".join(h[1] for h in heading_stack)

    def _merge_consecutive_text_segments(
        self, segments: list[DocumentSegment]
    ) -> list[DocumentSegment]:
        if not segments:
            return []

        merged: list[DocumentSegment] = []
        current: DocumentSegment | None = None

        for seg in segments:
            if seg.type == "text":
                if current is None:
                    current = DocumentSegment(
                        type="text",
                        raw_text=seg.raw_text,
                        start_line=seg.start_line,
                        end_line=seg.end_line,
                        metadata=dict(seg.metadata),
                    )
                else:
                    current.raw_text = f"{current.raw_text}\n\n{seg.raw_text}"
                    current.end_line = seg.end_line
                    if seg.metadata.get("heading_path"):
                        current.metadata["heading_path"] = seg.metadata["heading_path"]
            else:
                if current is not None:
                    merged.append(current)
                    current = None
                merged.append(seg)

        if current is not None:
            merged.append(current)

        return merged


def segment_document(
    text: str,
    diagram_languages: set[str] | None = None,
    merge_consecutive_text: bool = True,
    track_headings: bool = True,
) -> list[DocumentSegment]:
    return DocumentSegmenter(
        diagram_languages=diagram_languages,
        merge_consecutive_text=merge_consecutive_text,
        track_headings=track_headings,
    ).segment(text)