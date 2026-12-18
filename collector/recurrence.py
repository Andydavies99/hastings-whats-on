"""Expand weekly, fortnightly and monthly events across the window."""
from __future__ import annotations

from datetime import date, timedelta

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

# Nothing on a weekly timetable is assumed to run on these.
CLOSED = {(12, 25), (12, 26), (1, 1)}


def is_closed(day: date) -> bool:
    return (day.month, day.day) in CLOSED


def is_festive(day: date) -> bool:
    """Christmas week: weekly timetables are often suspended, so flag as unconfirmed."""
    return (day.month == 12 and day.day >= 24) or (day.month == 1 and day.day <= 1)


def occurs(day: date, weekdays: list[str], frequency: str = "weekly",
           anchor: date | None = None, nth: int | None = None) -> bool:
    if DAYS[day.weekday()] not in weekdays:
        return False
    if frequency == "weekly":
        return True
    if frequency == "fortnightly":
        if anchor is None:
            raise ValueError("fortnightly events need an anchor date")
        return (day - anchor).days % 14 == 0
    if frequency == "monthly":
        if nth is None:
            raise ValueError("monthly events need nth")
        if nth == -1:
            return (day + timedelta(days=7)).month != day.month
        return (day.day - 1) // 7 + 1 == nth
    raise ValueError(f"unknown frequency {frequency!r}")
