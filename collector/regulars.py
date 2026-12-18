"""Load regulars.yaml and expand it across the window."""
from __future__ import annotations

from datetime import time
from pathlib import Path

import yaml

from .categories import CATEGORIES
from .models import Event, Window, end_datetime
from .recurrence import DAYS, is_closed, is_festive, occurs

PATH = Path(__file__).with_name("regulars.yaml")


def load(path: Path = PATH) -> list[dict]:
    entries = yaml.safe_load(path.read_text(encoding="utf-8"))
    for e in entries:
        where = f"{e.get('name')} / {e.get('venue')}"
        days = e["weekday"] if isinstance(e["weekday"], list) else [e["weekday"]]
        if not set(days) <= set(DAYS):
            raise ValueError(f"{where}: bad weekday {days}")
        if not e["categories"] or not set(e["categories"]) <= set(CATEGORIES):
            raise ValueError(f"{where}: bad categories {e['categories']}")
        e["weekday"] = days
    return entries


def expand(window: Window, path: Path = PATH) -> list[Event]:
    out = []
    for e in load(path):
        if not e.get("active", True):
            continue
        start = time.fromisoformat(e["time"]) if e.get("time") else None
        end = time.fromisoformat(e["end"]) if e.get("end") else None
        for day in window.days():
            if is_closed(day) or not occurs(
                day, e["weekday"], e.get("frequency", "weekly"), e.get("anchor"), e.get("nth")
            ):
                continue
            out.append(Event(
                title=e["name"], day=day, at=start, end=end_datetime(day, start, end),
                venue=e["venue"], area=e["area"], categories=list(e["categories"]),
                price=e.get("price"), url=e.get("url"), source="regulars", recurring=True,
                verified=bool(e.get("verified")) and not is_festive(day),
            ))
    return out
