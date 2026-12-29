from __future__ import annotations

from dataclasses import dataclass
from typing import Any

SPAN_CLAMPED = "span_clamped"
SPAN_TRUNCATED_OVERLAP = "span_truncated_overlap"
INVALID_SPAN_VALUE = "invalid_span_value"
NESTED_TABLE_EXTRACTED = "nested_table_extracted"
HEADER_ROW_MERGED = "header_row_merged"
HEADER_PARENT_CARRIED = "header_parent_carried"
ROW_DROPPED = "row_dropped"
COLUMN_DROPPED = "column_dropped"
GRID_REALIGNED = "grid_realigned"
VALUE_DROPPED = "value_dropped"


@dataclass(frozen=True, slots=True)
class Repair:
    """A provisional record of a change made while building or normalizing a table."""

    kind: str
    stage: str
    location: tuple[int, int] | None
    before: str | None = None
    after: str | None = None
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-safe record."""
        return {
            "kind": self.kind,
            "stage": self.stage,
            "location": list(self.location) if self.location is not None else None,
            "before": self.before,
            "after": self.after,
            "detail": self.detail,
        }
