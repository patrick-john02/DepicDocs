from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from depicdocs.ir.repair import SPAN_CLAMPED, SPAN_TRUNCATED_OVERLAP, Repair
from depicdocs.models import TableData

CellKind = Literal["header", "data", "stub"]
SourceFormat = Literal["markdown", "html", "synthetic"]
_GENERIC_HEADER = re.compile(r"(?:col|column)_?\d+", re.IGNORECASE)
_HEADER_MARKERS = str.maketrans("", "", "*_\x60")


@dataclass(frozen=True, slots=True)
class RawCell:
    """Provisional frontend input to the grid builder."""

    text: str
    rowspan: int = 1
    colspan: int = 1
    kind: CellKind = "data"
    emphasized: bool = False


@dataclass(frozen=True, slots=True)
class Cell:
    """Provisional origin cell in an expanded table grid."""

    row: int
    col: int
    text: str
    rowspan: int = 1
    colspan: int = 1
    kind: CellKind = "data"
    emphasized: bool = False


@dataclass(frozen=True, slots=True)
class Table:
    """Provisional cell-level representation of a source table."""

    cells: tuple[Cell, ...]
    grid: tuple[tuple[Cell | None, ...], ...]
    n_rows: int
    n_cols: int
    header_rows: int
    source_format: SourceFormat
    source_text: str
    nested: tuple[Table, ...] = ()
    repairs: tuple[Repair, ...] = ()

    def data_rows(self) -> range:
        return range(self.header_rows, self.n_rows)

    def flat_header_texts(self) -> list[str]:
        if not self.header_rows:
            return []
        if self.header_rows == 1:
            return [cell.text if cell is not None else "" for cell in self.grid[0]]
        return [
            " > ".join(dict.fromkeys(cell.text for cell in self._column_headers(col) if cell.text))
            for col in range(self.n_cols)
        ]

    def flat_data_rows(self) -> list[list[str]]:
        return [
            [cell.text if cell is not None else "" for cell in self.grid[row]]
            for row in self.data_rows()
        ]

    def _column_headers(self, col: int) -> list[Cell]:
        headers: list[Cell] = []
        seen: set[tuple[int, int]] = set()
        for row in range(self.header_rows):
            cell = self.grid[row][col]
            if cell is not None and (cell.row, cell.col) not in seen:
                headers.append(cell)
                seen.add((cell.row, cell.col))
        return headers

    def column_path(self, col: int) -> tuple[str, ...]:
        path: list[str] = []
        for cell in self._column_headers(col):
            plain = cell.text.translate(_HEADER_MARKERS).strip()
            if not plain or _GENERIC_HEADER.fullmatch(plain):
                continue
            if not path or cell.text.casefold() != path[-1].casefold():
                path.append(cell.text)
        return tuple(path)

    def column_label(self, col: int, sep: str = " > ") -> str:
        return sep.join(self.column_path(col)) or f"Column_{col + 1}"

    def to_table_data(self) -> TableData:
        return TableData(
            headers=[self.column_label(col) for col in range(self.n_cols)],
            rows=self.flat_data_rows(),
            raw_str=self.source_text,
            repairs=self.repairs,
        )

    @classmethod
    def from_table_data(cls, td: TableData) -> Table:
        rows = [[RawCell(text, kind="header") for text in td.headers]]
        rows.extend([RawCell(text) for text in row] for row in td.rows)
        return build_table(rows, header_rows=1, source_format="synthetic", source_text=td.raw_str)

    def structurally_equal(self, other: Table) -> bool:
        return (self.n_rows, self.n_cols, self.header_rows, self.cells) == (
            other.n_rows,
            other.n_cols,
            other.header_rows,
            other.cells,
        )


class TableTooLarge(ValueError):
    """The expanded grid exceeds the configured slot budget."""


def build_table(
    rows: Sequence[Sequence[RawCell]],
    *,
    header_rows: int,
    source_format: SourceFormat,
    source_text: str,
    nested: Sequence[Table] = (),
    max_cells: int = 200_000,
    row_group_ends: Sequence[int] | None = None,
) -> Table:
    """Build a provisional grid and enforce the slot budget before filling spans."""
    n_rows = len(rows)
    if not 0 <= header_rows <= n_rows:
        raise ValueError("header_rows must be between zero and the number of rows")
    if max_cells < 0:
        raise ValueError("max_cells must be nonnegative")

    occupied: dict[tuple[int, int], Cell] = {}
    cells: list[Cell] = []
    repairs: list[Repair] = []
    stage = f"frontend:{source_format}"
    n_cols = 0

    for row, raw_row in enumerate(rows):
        col = 0
        for input_col, raw in enumerate(raw_row):
            while (row, col) in occupied:
                col += 1
            requested_rowspan = raw.rowspan
            if requested_rowspan == 0 and row_group_ends is not None:
                requested_rowspan = row_group_ends[row] - row
            rowspan = min(max(requested_rowspan, 1), 65_534, n_rows - row)
            colspan = min(max(raw.colspan, 1), 1_000)
            location = (row, input_col)
            if (rowspan, colspan) != (requested_rowspan, raw.colspan):
                repairs.append(
                    Repair(
                        SPAN_CLAMPED,
                        stage,
                        location,
                        f"{raw.rowspan}x{raw.colspan}",
                        f"{rowspan}x{colspan}",
                    )
                )

            for offset in range(1, colspan):
                if (row, col + offset) in occupied:
                    repairs.append(
                        Repair(SPAN_TRUNCATED_OVERLAP, stage, location, str(colspan), str(offset))
                    )
                    colspan = offset
                    break

            n_cols = max(n_cols, col + colspan)
            if n_rows * n_cols > max_cells:
                raise TableTooLarge(f"Expanded table exceeds {max_cells} grid cells")

            cell = Cell(row, col, raw.text, rowspan, colspan, raw.kind, raw.emphasized)
            cells.append(cell)
            for covered_row in range(row, row + rowspan):
                for covered_col in range(col, col + colspan):
                    occupied[(covered_row, covered_col)] = cell
            col += colspan

    grid = tuple(tuple(occupied.get((row, col)) for col in range(n_cols)) for row in range(n_rows))
    return Table(
        tuple(cells),
        grid,
        n_rows,
        n_cols,
        header_rows,
        source_format,
        source_text,
        tuple(nested),
        tuple(repairs),
    )
