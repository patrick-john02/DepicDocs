from __future__ import annotations

import logging
import re
from bisect import bisect_right
from collections.abc import Iterator
from html.parser import HTMLParser
from typing import Any

from markdown_it import MarkdownIt
from markdown_it.token import Token

from depicdocs.models import DocumentSegment

logger = logging.getLogger(__name__)

# Match markdown-it rules_core.normalize.NEWLINES_RE so token maps index these lines.
_LINE_BREAK_RE = re.compile(r"\r\n?|\n")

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

HTML_TABLE_PATTERN = re.compile(r"<table(?=[\s/>])", re.IGNORECASE)
HTML_IMAGE_PATTERN = re.compile(r"<\s*img\b[^>]*>", re.IGNORECASE)
HTML_IMG_SRC_PATTERN = re.compile(r'src=["\'](.*?)["\']', re.IGNORECASE)
HTML_IMG_ALT_PATTERN = re.compile(r'alt=["\'](.*?)["\']', re.IGNORECASE)


class _HTMLTableScanner(HTMLParser):
    """Track outer table boundaries without matching tags inside comments or attributes."""

    def __init__(self) -> None:
        super().__init__()
        self.open_tables: list[tuple[int, int]] = []
        self.tables: list[tuple[tuple[int, int], tuple[int, int]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self.open_tables.append(self.getpos())

    def handle_endtag(self, tag: str) -> None:
        if tag == "table" and self.open_tables:
            start = self.open_tables.pop()
            if not self.open_tables:
                self.tables.append((start, self.getpos()))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        # Self-closing table tags have no rows to isolate.
        pass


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

        lines = _LINE_BREAK_RE.split(text)
        tokens: list[Token] = self.md.parse(text)

        raw_segments: list[DocumentSegment] = []
        heading_stack: list[tuple[int, str]] = []
        unclosed_tables: set[tuple[int, int]] = set()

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
                html_segments, i = self._segment_html_block(
                    tokens, i, lines, self._current_heading_path(heading_stack), unclosed_tables
                )
                raw_segments.extend(html_segments)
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

    def _segment_html_block(
        self,
        tokens: list[Token],
        index: int,
        lines: list[str],
        heading_path: str,
        unclosed_tables: set[tuple[int, int]],
    ) -> tuple[list[DocumentSegment], int]:
        token = tokens[index]
        start, end = self._get_token_lines(token, lines)
        next_index = index + 1
        if start == end:
            return [], next_index

        content = token.content or self._slice_lines(lines, start, end)
        if not HTML_TABLE_PATTERN.search(content):
            return [self._html_text_segment(content, start + 1, end, heading_path)], next_index

        scanner = _HTMLTableScanner()
        scanner.feed(content)
        if scanner.open_tables:
            opening_line, column = scanner.open_tables[0]
            if (start + opening_line, column) in unclosed_tables:
                return self._html_segments(content, start, heading_path, scanner), next_index

            # A CommonMark HTML block can stop at a blank line inside a table.
            completed = len(scanner.tables)
            recovered_end = end
            for line_index, line in self._html_scan_lines(
                lines, tokens, next_index, end, len(lines)
            ):
                scanner.feed(line)
                if len(scanner.tables) > completed:
                    completed = len(scanner.tables)
                    recovered_end = line_index + 1
                if not scanner.open_tables:
                    break

            # Openings still stacked at EOF cannot close when encountered again.
            unclosed_tables.update((start + line, col) for line, col in scanner.open_tables)
            if recovered_end > end:
                original_end = end
                end = recovered_end
                # Preserve any trailing lines owned by a token that crosses the boundary.
                while next_index < len(tokens):
                    line_map = tokens[next_index].map
                    if line_map is not None:
                        if line_map[0] >= end:
                            break
                        end = max(end, line_map[1])
                    next_index += 1
                content = self._slice_lines(lines, start, end)
                # Rebuild through the full extent of the consumed tokens.
                scanner = _HTMLTableScanner()
                scanner.feed(self._slice_lines(lines, start, original_end) + "\n")
                for _, line in self._html_scan_lines(lines, tokens, index + 1, original_end, end):
                    scanner.feed(line)

        return self._html_segments(content, start, heading_path, scanner), next_index

    def _html_segments(
        self, content: str, start: int, heading_path: str, scanner: _HTMLTableScanner
    ) -> list[DocumentSegment]:
        line_offsets = [0, *(match.end() for match in re.finditer("\n", content))]
        segments: list[DocumentSegment] = []
        cursor = 0
        for table_start, close_tag in scanner.tables:
            left = line_offsets[table_start[0] - 1] + table_start[1]
            closing_offset = line_offsets[close_tag[0] - 1] + close_tag[1]
            right = content.index(">", closing_offset) + 1
            piece = self._html_text_piece(content, cursor, left, line_offsets, start, heading_path)
            if piece is not None:
                segments.append(piece)
            segments.append(
                DocumentSegment(
                    "html_table",
                    content[left:right],
                    start + table_start[0],
                    start + bisect_right(line_offsets, right - 1),
                    {"element": "html_table", "heading_path": heading_path},
                )
            )
            cursor = right

        tail = self._html_text_piece(
            content, cursor, len(content), line_offsets, start, heading_path
        )
        if tail is not None:
            if scanner.open_tables:
                tail.metadata["unclosed_table"] = True
            segments.append(tail)
        return segments

    def _html_scan_lines(
        self, lines: list[str], tokens: list[Token], token_index: int, start: int, end: int
    ) -> Iterator[tuple[int, str]]:
        fence_end = start
        for line_index in range(start, end):
            while token_index < len(tokens):
                token = tokens[token_index]
                line_map = token.map
                if line_map is not None:
                    if line_map[0] > line_index:
                        break
                    if token.type == "fence":
                        fence_end = line_map[1]
                token_index += 1

            # Fence contents remain in the source slice, but cannot close a table.
            yield line_index, "\n" if line_index < fence_end else lines[line_index] + "\n"

    def _html_text_piece(
        self,
        content: str,
        left: int,
        right: int,
        line_offsets: list[int],
        block_start: int,
        heading_path: str,
    ) -> DocumentSegment | None:
        piece = content[left:right]
        stripped = piece.strip()
        if not stripped:
            return None
        start = left + len(piece) - len(piece.lstrip())
        end = left + len(piece.rstrip()) - 1
        return self._html_text_segment(
            stripped,
            block_start + bisect_right(line_offsets, start),
            block_start + bisect_right(line_offsets, end),
            heading_path,
        )

    def _html_text_segment(
        self, content: str, start: int, end: int, heading_path: str
    ) -> DocumentSegment:
        image = HTML_IMAGE_PATTERN.search(content)
        if image is None:
            return DocumentSegment(
                "text",
                content.strip(),
                start,
                end,
                {"element": "html_block", "heading_path": heading_path},
            )

        tag = image.group()
        src = HTML_IMG_SRC_PATTERN.search(tag)
        alt = HTML_IMG_ALT_PATTERN.search(tag)
        return DocumentSegment(
            "image",
            content.strip(),
            start,
            end,
            {
                "element": "html_image",
                "src": src.group(1) if src else "",
                "alt": alt.group(1) if alt else "",
                "heading_path": heading_path,
            },
        )

    def _get_token_lines(self, token: Token, lines: list[str]) -> tuple[int, int]:
        if token.map:
            return token.map[0], token.map[1]
        logger.debug("Token %s has no source line map", token.type)
        return 0, 0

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
