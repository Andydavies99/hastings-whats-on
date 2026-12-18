"""The event record shared by every source, plus small text/time helpers."""
from __future__ import annotations

import hashlib
import html
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

LONDON = ZoneInfo("Europe/London")
WINDOW_DAYS = 14
# The file is rebuilt weekly but the widget always shows 14 days from today, so it
# needs events for six days past the published window.
LOOKAHEAD_DAYS = 6


@dataclass
class Window:
    start: date
    length: int = WINDOW_DAYS

    @property
    def end(self) -> date:
        return self.start + timedelta(days=self.length - 1)

    def days(self) -> list[date]:
        return [self.start + timedelta(days=i) for i in range(self.length)]

    def __contains__(self, d: date) -> bool:
        return self.start <= d <= self.end


@dataclass
class Event:
    title: str
    day: date
    source: str
    at: time | None = None          # None = time not given by the source
    end: datetime | None = None     # naive, London local
    venue: str = ""
    address: str = ""               # used for area checks, not published
    area: str = ""
    categories: list[str] = field(default_factory=list)
    hint: str | None = None         # category suggested by the source itself
    price: str | None = None
    url: str | None = None
    recurring: bool = False
    verified: bool = True
    description: str = ""           # used for categorising, not published
    screening: bool = False         # an ordinary film screening; dropped later

    def __post_init__(self) -> None:
        self.title = clean(self.title)
        self.venue = clean(self.venue)
        self.address = clean(self.address)
        self.description = clean(self.description)[:600]
        if self.price is not None:
            self.price = clean(self.price)[:40] or None
        if self.url and not re.match(r"https?://", self.url):
            self.url = None

    def to_json(self) -> dict:
        start = (
            datetime.combine(self.day, self.at).isoformat()
            if self.at
            else self.day.isoformat()
        )
        key = f"{self.title}|{self.day}|{self.venue}".lower()
        return {
            "id": event_id(key),
            "title": self.title,
            "start": start,
            "end": self.end.isoformat() if self.end else None,
            "venue": self.venue,
            "area": self.area,
            "categories": self.categories,
            "price": self.price,
            "url": self.url,
            "source": self.source,
            "recurring": self.recurring,
            "verified": self.verified,
        }


def clean(text: str | None) -> str:
    """Strip tags, entities and runs of whitespace."""
    if not text:
        return ""
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(text)))
    return re.sub(r"\s+", " ", text).strip()


def to_london(value: datetime) -> datetime:
    """Naive London-local datetime from an aware (or already local) one."""
    if value.tzinfo:
        value = value.astimezone(LONDON)
    return value.replace(tzinfo=None, microsecond=0)


def parse_iso(value: str) -> tuple[date, time | None]:
    """'2026-12-31' or any ISO datetime -> (day, time or None)."""
    value = value.strip()
    if len(value) <= 10:
        return date.fromisoformat(value), None
    dt = to_london(datetime.fromisoformat(value.replace("Z", "+00:00")))
    return dt.date(), dt.time()


def event_id(key: str) -> str:
    return hashlib.sha1(key.encode()).hexdigest()


_CLOCK = re.compile(r"(?<![\d£.])(\d{1,2})(?:[.:](\d{2}))?\s*(am|pm|noon)?(?![\d])", re.I)


def parse_time_range(text: str) -> tuple[time | None, time | None]:
    """'1.30pm to 3.30pm', '10am-12 noon', '5 to 7pm', '19:30' -> (start, end)."""
    text = re.sub(r"\bmidday\b|\bnoon\b", "12pm", text.lower())
    text = re.sub(r"\b12\s*12pm", "12pm", text).replace("midnight", "11:59pm")
    text = text.replace("a.m.", "am").replace("p.m.", "pm").replace("a.m", "am").replace("p.m", "pm")
    found = []
    for m in _CLOCK.finditer(text):
        hour, minute, half = int(m[1]), int(m[2] or 0), m[3]
        if hour > 23 or minute > 59 or not (half or m[2]) and not found and "to" not in text and "-" not in text:
            continue
        found.append([hour, minute, half])
        if len(found) == 2:
            break
    if not found:
        return None, None
    if len(found) == 2 and not found[0][2] and found[1][2]:
        # "5 to 7pm" -> 5pm, but "11 to 1pm" -> 11am
        found[0][2] = found[1][2] if found[0][0] % 12 <= found[1][0] % 12 else "am"
    out = []
    for hour, minute, half in found:
        if half == "pm" and hour < 12:
            hour += 12
        elif half == "am" and hour == 12:
            hour = 0
        out.append(time(hour, minute))
    if not any(f[2] for f in found) and not re.search(r"\d[.:]\d{2}", text):
        return None, None  # bare numbers with no am/pm are not a time
    return out[0], out[1] if len(out) == 2 else None


def end_datetime(day: date, start: time | None, end: time | None) -> datetime | None:
    if not (start and end) or start == end:
        return None
    return datetime.combine(day + timedelta(days=1) if end < start else day, end)
