"""Combined resident-night monthly ranges from the personal-rules sheet."""

from __future__ import annotations

from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Iterable, Mapping, NamedTuple

import pandas as pd


RESIDENT_NIGHT_CAP_RULE_SHIFT = "תורנויות לילה"
RESIDENT_NIGHT_SHIFTS = frozenset({"ת.מיון", "ת.מיון 2"})


def _text(value: object) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).replace("\u200e", "").replace("\u200f", "").replace("\xa0", " ").strip()


class ResidentNightLimits(NamedTuple):
    maximums: dict[str, int]
    minimums: dict[str, int]


def combined_resident_night_limits(
    frame: pd.DataFrame,
    *,
    defaults: Mapping[str, int],
    worker_names: set[str],
) -> ResidentNightLimits:
    """Read whole-month ranges; equal minimum/maximum requests an exact count.

    An explicit sheet value overrides the legacy default for that worker.
    Blank/malformed values and conflicting duplicate rows fail before scheduling.
    """
    caps = dict(defaults)
    minimums: dict[str, int] = {}
    if frame is None or frame.empty:
        return ResidentNightLimits(caps, minimums)
    frame = frame.rename(columns={column: _text(column) for column in frame.columns})
    if "שיבוץ" not in frame.columns:
        return ResidentNightLimits(caps, minimums)
    name_column = "שם" if "שם" in frame.columns else "What"
    configured: dict[str, tuple[int, int]] = {}
    for row_number, (_, row) in enumerate(frame.iterrows(), start=2):
        if _text(row.get("שיבוץ")) != RESIDENT_NIGHT_CAP_RULE_SHIFT:
            continue
        name = _text(row.get(name_column))
        context = f"כללים אישיים row {row_number} ({name or 'missing שם'})"
        if name not in worker_names:
            raise ValueError(f"{context}: שם must match a worker in עובדים")
        if _text(row.get("איוש")) not in {"", "משמרת"}:
            raise ValueError(f"{context}: איוש must be משמרת for תורנויות לילה")
        if _text(row.get("יום")):
            raise ValueError(f"{context}: leave יום blank for a combined monthly cap")
        raw_minimum = _text(row.get("מכסה מינימלית בחודש"))
        try:
            minimum = Decimal(raw_minimum or "0")
        except InvalidOperation:
            raise ValueError(f"{context}: מכסה מינימלית בחודש must be a nonnegative integer") from None
        if not minimum.is_finite() or minimum < 0 or minimum != minimum.to_integral_value():
            raise ValueError(f"{context}: מכסה מינימלית בחודש must be a nonnegative integer")
        raw = _text(row.get("מכסה מקסימלית בחודש"))
        try:
            number = Decimal(raw)
        except InvalidOperation:
            raise ValueError(f"{context}: מכסה מקסימלית בחודש must be a nonnegative integer") from None
        if not number.is_finite() or number < 0 or number != number.to_integral_value():
            raise ValueError(f"{context}: מכסה מקסימלית בחודש must be a nonnegative integer")
        maximum = int(number)
        if minimum > maximum:
            raise ValueError(f"{context}: מכסה מינימלית בחודש must not exceed מכסה מקסימלית בחודש")
        bounds = (int(minimum), maximum)
        if name in configured and configured[name] != bounds:
            raise ValueError(f"{context}: conflicting combined night caps for the same worker")
        configured[name] = bounds
    caps.update({name: maximum for name, (_, maximum) in configured.items()})
    minimums.update({name: minimum for name, (minimum, _) in configured.items()})
    return ResidentNightLimits(caps, minimums)


def combined_resident_night_caps(
    frame: pd.DataFrame, *, defaults: Mapping[str, int], worker_names: set[str],
) -> dict[str, int]:
    """Compatibility accessor for consumers that need only the upper bounds."""
    return combined_resident_night_limits(frame, defaults=defaults, worker_names=worker_names).maximums


def resident_night_minimums_preserved(
    before: Mapping[str, int], after: Mapping[str, int], minimums: Mapping[str, int],
) -> bool:
    """Balancing may not undo a fulfilled minimum or progress towards one."""
    return all(
        min(after.get(name, 0), minimum) >= min(before.get(name, 0), minimum)
        for name, minimum in minimums.items()
    )


def resident_night_minimum_shortfalls(
    counts: Mapping[str, int], minimums: Mapping[str, int],
) -> list[dict[str, object]]:
    return [
        {"name": name, "minimum": minimum, "assigned": counts.get(name, 0), "missing": minimum - counts.get(name, 0)}
        for name, minimum in sorted(minimums.items()) if counts.get(name, 0) < minimum
    ]


def resident_night_cap_allows(
    name: str,
    shift: str,
    current_count: int,
    caps: Mapping[str, int],
) -> bool:
    return shift not in RESIDENT_NIGHT_SHIFTS or name not in caps or current_count < caps[name]


def resident_night_cap_reason(
    name: str,
    shift_date: date,
    shift: str,
    assignments: Mapping[tuple[str, str], set[str]],
    caps: Mapping[str, int],
    *,
    evaluating_current_assignment: bool = False,
) -> str | None:
    """Use current-month assignments for the exported candidate/request audit."""
    if shift not in RESIDENT_NIGHT_SHIFTS or name not in caps:
        return None
    month = shift_date.strftime("%Y-%m")
    count = sum(
        len(shifts.intersection(RESIDENT_NIGHT_SHIFTS))
        for (day, worker), shifts in assignments.items()
        if worker == name and day.startswith(month)
    )
    if evaluating_current_assignment and shift in assignments.get((shift_date.isoformat(), name), set()):
        count -= 1
    return None if resident_night_cap_allows(name, shift, count, caps) else "resident-monthly-cap"


def assert_resident_night_caps(
    assignments: Iterable[tuple[str, str, str]],
    month: str,
    caps: Mapping[str, int],
) -> None:
    """Never return/export a roster if a later stage breached a hard cap."""
    counts = Counter(
        name for day, shift, name in assignments
        if day.startswith(month) and shift in RESIDENT_NIGHT_SHIFTS
    )
    violations = [f"{name}: {counts[name]} > {maximum}" for name, maximum in caps.items() if counts[name] > maximum]
    if violations:
        raise RuntimeError("Combined monthly resident-night cap exceeded: " + "; ".join(violations))
