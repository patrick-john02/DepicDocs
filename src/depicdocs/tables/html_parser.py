from __future__ import annotations

import re

from bs4 import BeautifulSoup
from bs4.element import CData, NavigableString, Tag

from depicdocs.models import TableData

# Table-structure tags stay transparent to preserve existing nested-table output.
_BREAK_TAGS = frozenset(
    {
        "br",
        "p",
        "div",
        "li",
        "ul",
        "ol",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "hr",
        "blockquote",
        "pre",
    }
)


class HTMLTableParser:
    def __init__(self, parser_engine: str = "html.parser") -> None:
        self.parser_engine = parser_engine

    def parse(self, html_str: str) -> TableData | None:
        stripped_str = html_str.strip()
        if not stripped_str:
            return None

        soup = BeautifulSoup(stripped_str, self.parser_engine)
        table = soup.find("table")
        if not table or not isinstance(table, Tag):
            return None

        headers: list[str] = []
        rows: list[list[str]] = []

        thead = table.find("thead")
        if thead and isinstance(thead, Tag):
            header_row = thead.find("tr")
            if header_row and isinstance(header_row, Tag):
                headers = [
                    self._clean_text(self._cell_text(th))
                    for th in header_row.find_all(["th", "td"])
                ]

        tbody = table.find("tbody")
        if tbody and isinstance(tbody, Tag):
            tr_elements = tbody.find_all("tr")
        else:
            tr_elements = table.find_all("tr")

        for tr in tr_elements:
            if thead and tr.parent == thead:
                continue

            th_cells = tr.find_all("th")
            td_cells = tr.find_all("td")

            if not headers and th_cells and not td_cells:
                headers = [self._clean_text(self._cell_text(th)) for th in th_cells]
                continue

            if not headers and not rows:
                headers = [
                    self._clean_text(self._cell_text(cell)) for cell in (th_cells or td_cells)
                ]
                continue

            cells = tr.find_all(["td", "th"])
            if cells:
                row_data = [self._clean_text(self._cell_text(c)) for c in cells]
                if any(row_data):
                    rows.append(row_data)

        if not headers and not rows:
            return None

        normalized_headers, normalized_rows = self._normalize_grid(headers, rows)

        if not normalized_headers or not normalized_rows:
            return None

        return TableData(
            headers=normalized_headers,
            rows=normalized_rows,
            raw_str=str(table),
        )

    def _cell_text(self, cell: Tag) -> str:
        parts: list[str] = []
        for node in cell.descendants:
            if isinstance(node, Tag) and node.name in _BREAK_TAGS:
                parts.append(" ")
            elif type(node) in (NavigableString, CData):
                parts.append(str(node))
        return "".join(parts)

    def _clean_text(self, text: str) -> str:
        return re.sub(r"\s+", " ", text).strip()

    def _clean_header_label(self, text: str) -> str:
        cleaned = re.sub(r"[*_`]", "", text).strip()
        return re.sub(r"\s+", " ", cleaned)

    def _is_generic_header(self, text: str) -> bool:
        clean = self._clean_header_label(text).lower()
        return not clean or bool(re.match(r"^(column|col)_?\d+$", clean))

    def _is_numeric(self, text: str) -> bool:
        clean = self._clean_header_label(text)
        return bool(re.match(r"^[\$€£]?\d+(\.\d+)?%?$", clean))

    # Universal sub-header detection for multi-level tables
    def _is_sub_header_row(
        self,
        row: list[str],
        headers: list[str],
        next_rows: list[list[str]] | None = None,
    ) -> bool:
        non_empty = [c for c in row if c.strip()]
        if len(non_empty) < 2:
            return False

        bold_count = sum(
            1
            for c in non_empty
            if (c.startswith("**") and c.endswith("**"))
            or (c.startswith("__") and c.endswith("__"))
        )
        if bold_count == len(non_empty):
            return True

        generic_header_count = sum(1 for h in headers if self._is_generic_header(h))
        if generic_header_count / max(1, len(headers)) >= 0.7 and next_rows:
            next_non_empty = [c for r in next_rows for c in r if c.strip()]
            has_numeric_data = any(self._is_numeric(c) for c in next_non_empty)
            row_has_labels = any(not self._is_numeric(c) for c in non_empty)
            return has_numeric_data and row_has_labels

        return False

    # Auto-aligns sparse tables produced by extractors where cell columns are shifted
    def _try_align_sparse_shifted_grid(
        self, headers: list[str], rows: list[list[str]]
    ) -> tuple[list[str], list[list[str]]] | None:
        if len(headers) < 6:
            return None

        generic_count = sum(1 for h in headers if self._is_generic_header(h))
        if generic_count < 4:
            return None

        active_rows = [[c.strip() for c in r if c.strip()] for r in rows]
        counts = [len(items) for items in active_rows if items]
        if not counts:
            return None

        target_count = max(set(counts), key=counts.count)
        if target_count < 2 or len(headers) <= target_count + 1:
            return None

        header_items = [c.strip() for c in headers if c.strip() and not self._is_generic_header(c)]
        first_row_items = active_rows[0] if active_rows else []

        aligned_headers: list[str] = []
        data_start_index = 0

        has_numerics = any(self._is_numeric(c) for c in first_row_items)
        if len(first_row_items) == target_count and has_numerics:
            labels = [c for c in first_row_items if not self._is_numeric(c)]
            numerics = [c for c in first_row_items if self._is_numeric(c)]
            primary_label = labels[0] if labels else (header_items[0] if header_items else "Item")
            aligned_headers = [self._clean_header_label(primary_label)] + [
                self._clean_header_label(n) for n in numerics
            ]
            data_start_index = 1
        elif header_items and len(header_items) == target_count:
            aligned_headers = [self._clean_header_label(h) for h in header_items]
        else:
            return None

        aligned_rows: list[list[str]] = []
        for items in active_rows[data_start_index:]:
            if len(items) == target_count:
                labels = [c for c in items if not self._is_numeric(c)]
                numerics = [c for c in items if self._is_numeric(c)]
                if len(labels) == 1 and len(numerics) == target_count - 1:
                    aligned_rows.append([labels[0]] + numerics)
                else:
                    aligned_rows.append(items)
            elif len(items) < target_count:
                aligned_rows.append(items + [""] * (target_count - len(items)))
            else:
                aligned_rows.append(items[:target_count])

        return aligned_headers, aligned_rows

    def _normalize_grid(
        self, headers: list[str], rows: list[list[str]]
    ) -> tuple[list[str], list[list[str]]]:
        sparse_result = self._try_align_sparse_shifted_grid(headers, rows)
        if sparse_result is not None:
            return sparse_result

        max_cols = max(len(headers), max((len(r) for r in rows), default=0))
        padded_headers = headers + [""] * (max_cols - len(headers))
        padded_rows = [r + [""] * (max_cols - len(r)) for r in rows]

        # Multi-header merging heuristic
        if padded_rows and self._is_sub_header_row(padded_rows[0], padded_headers, padded_rows[1:]):
            sub_headers = padded_rows.pop(0)
            merged_headers: list[str] = []
            for top, sub in zip(padded_headers, sub_headers):
                top_clean = self._clean_header_label(top)
                sub_clean = self._clean_header_label(sub)

                if self._is_generic_header(top) and sub_clean:
                    merged_headers.append(sub_clean)
                elif top_clean and not sub_clean:
                    merged_headers.append(top_clean)
                elif top_clean and sub_clean:
                    if top_clean.lower() == sub_clean.lower():
                        merged_headers.append(top_clean)
                    else:
                        merged_headers.append(f"{top_clean} ({sub_clean})")
                else:
                    merged_headers.append("")
            padded_headers = merged_headers

        # Ghost column pruning
        active_indices: list[int] = []
        for col_idx in range(max_cols):
            h_val = padded_headers[col_idx] if col_idx < len(padded_headers) else ""
            has_data = any(r[col_idx].strip() for r in padded_rows if col_idx < len(r))
            if not self._is_generic_header(h_val) or has_data:
                active_indices.append(col_idx)

        final_headers: list[str] = []
        for idx in active_indices:
            h_text = padded_headers[idx] if idx < len(padded_headers) else ""
            clean_h = self._clean_header_label(h_text)
            if not clean_h:
                final_headers.append(f"Column_{len(final_headers) + 1}")
            else:
                final_headers.append(clean_h)

        final_rows: list[list[str]] = []
        for r in padded_rows:
            row_data = [r[idx].strip() if idx < len(r) else "" for idx in active_indices]
            if any(row_data):
                final_rows.append(row_data)

        return final_headers, final_rows


def parse_html_table(html_str: str) -> TableData | None:
    return HTMLTableParser().parse(html_str)
