"""Repair profiles for flat table grids."""

from __future__ import annotations

import re
from collections import Counter
from typing import Literal, get_args

from depicdocs.ir.repair import (
    COLUMN_DROPPED,
    GRID_REALIGNED,
    HEADER_PARENT_CARRIED,
    HEADER_ROW_MERGED,
    ROW_DROPPED,
    VALUE_DROPPED,
    Repair,
)
from depicdocs.tables.normalize.legacy import (
    _clean_header_label,
    _is_bold_row,
    _is_fragment_row,
    _is_generic_header,
    _is_sub_header_row,
    _try_align_sparse_shifted_grid,
)

RepairProfile = Literal["off", "conservative", "aggressive"]
REPAIR_PROFILES: tuple[RepairProfile, ...] = get_args(RepairProfile)

# Underscores inside a word belong to names such as user_id, not to emphasis.
_HEADER_MARKUP = re.compile(r"[*`]|(?<!\w)_++|(?<!_)_++(?!\w)")
_SPACE = re.compile(r"\s+")

NormalizedGrid = tuple[list[str], list[list[str]], tuple[Repair, ...]]


def check_profile(profile: str) -> None:
    if profile not in REPAIR_PROFILES:
        raise ValueError(
            f"Unknown repair profile {profile!r}. Valid names: {', '.join(REPAIR_PROFILES)}"
        )


def normalize_grid(
    headers: list[str],
    rows: list[list[str]],
    *,
    profile: RepairProfile = "conservative",
    filter_fragments: bool = False,
    first_data_row: int = 1,
) -> NormalizedGrid:
    """Normalize a flat grid and record every change that drops or relabels content.

    ``conservative`` keeps each data value in its source column. ``aggressive`` also
    guesses header rows, realigns sparse grids, and can drop values. Only that profile
    uses ``filter_fragments``. Repair locations are source grid coordinates.
    """
    check_profile(profile)
    stage = f"normalize:{profile}"

    if profile == "aggressive":
        aligned = _try_align_sparse_shifted_grid(headers, rows, filter_fragments=filter_fragments)
        if aligned is not None:
            repairs = _realignment_repairs(headers, rows, *aligned, first_data_row, stage)
            return *aligned, repairs

    width = max(len(headers), max((len(row) for row in rows), default=0))
    headers = headers + [""] * (width - len(headers))
    body = [
        (index, row + [""] * (width - len(row))) for index, row in enumerate(rows, first_data_row)
    ]
    if profile == "off":
        return (
            _label_headers(headers, profile),
            [[cell.strip() for cell in row] for _, row in body],
            (),
        )

    log: list[Repair] = []
    if body and _starts_with_sub_header(headers, [row for _, row in body], profile):
        index, sub_headers = body.pop(0)
        headers = _merge_sub_header(headers, sub_headers, index, profile, stage, log)

    kept: list[list[str]] = []
    for index, row in body:
        blank = not any(cell.strip() for cell in row)
        if blank or (profile == "aggressive" and filter_fragments and _is_fragment_row(row)):
            detail = "blank" if blank else "fragment"
            log.append(Repair(ROW_DROPPED, stage, (index, 0), _join(row), detail=detail))
        else:
            kept.append(row)

    active: list[int] = []
    for col, header in enumerate(headers):
        if not _is_generic_header(header) or any(row[col].strip() for row in kept):
            active.append(col)
        else:
            log.append(Repair(COLUMN_DROPPED, stage, (0, col), header, detail="empty"))

    return (
        _label_headers([headers[col] for col in active], profile),
        [[row[col].strip() for col in active] for row in kept],
        tuple(log),
    )


def _join(cells: list[str]) -> str:
    return " | ".join(cell.strip() for cell in cells if cell.strip())


def _clean_header(text: str, profile: RepairProfile) -> str:
    if profile == "aggressive":
        return _clean_header_label(text)
    return _SPACE.sub(" ", _HEADER_MARKUP.sub("", text)).strip()


def _label_headers(headers: list[str], profile: RepairProfile) -> list[str]:
    return [
        _clean_header(header, profile) or f"Column_{position}"
        for position, header in enumerate(headers, 1)
    ]


def _starts_with_sub_header(
    headers: list[str], rows: list[list[str]], profile: RepairProfile
) -> bool:
    if profile == "aggressive":
        return _is_sub_header_row(rows[0], headers, rows[1:])
    # Without rows below it, a bold row is the table's only data.
    return len(rows) > 1 and _is_bold_row(rows[0])


def _merge_sub_header(
    headers: list[str],
    sub_headers: list[str],
    row: int,
    profile: RepairProfile,
    stage: str,
    log: list[Repair],
) -> list[str]:
    merged: list[str] = []
    carried: list[Repair] = []
    parent = ""
    for col, (raw_top, raw_sub) in enumerate(zip(headers, sub_headers, strict=True)):
        top, sub = _clean_header(raw_top, profile), _clean_header(raw_sub, profile)
        if _is_generic_header(top):
            if sub and parent and profile == "conservative":
                label = f"{parent} ({sub})"
                carried.append(Repair(HEADER_PARENT_CARRIED, stage, (0, col), top, label))
            else:
                label = sub or top
        else:
            label = top if not sub or top.lower() == sub.lower() else f"{top} ({sub})"
            # A header without a label below it covers its own column only.
            parent = top if sub else ""
        merged.append(label)
    log.append(Repair(HEADER_ROW_MERGED, stage, (row, 0), _join(sub_headers), _join(merged)))
    log.extend(carried)
    return merged


def _realignment_repairs(
    headers: list[str],
    rows: list[list[str]],
    new_headers: list[str],
    new_rows: list[list[str]],
    first_data_row: int,
    stage: str,
) -> tuple[Repair, ...]:
    repairs = [Repair(GRID_REALIGNED, stage, None, _join(headers), _join(new_headers))]
    remaining = Counter(
        _clean_header_label(cell) for row in [new_headers, *new_rows] for cell in row
    )
    source = [(0, [cell if not _is_generic_header(cell) else "" for cell in headers])]
    source.extend(enumerate(rows, first_data_row))
    for index, row in source:
        for col, cell in enumerate(row):
            value = _clean_header_label(cell)
            if not value:
                continue
            if remaining[value]:
                remaining[value] -= 1
            else:
                repairs.append(Repair(VALUE_DROPPED, stage, (index, col), cell.strip()))
    return tuple(repairs)
