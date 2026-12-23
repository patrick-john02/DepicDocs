from dataclasses import dataclass

SPAN_CLAMPED = "span_clamped"
SPAN_TRUNCATED_OVERLAP = "span_truncated_overlap"
INVALID_SPAN_VALUE = "invalid_span_value"
NESTED_TABLE_EXTRACTED = "nested_table_extracted"


@dataclass(frozen=True, slots=True)
class Repair:
    """A provisional record of a change made while building a table."""

    kind: str
    stage: str
    location: tuple[int, int] | None
    before: str | None = None
    after: str | None = None
    detail: str = ""
