"""Visit 1066 Country: the official tourism calendar."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..models import Event, Window, clean, end_datetime, parse_time_range
from .active_hastings import weekdays

URL = "https://www.visit1066country.com/destinations/hastings/whats-on"
LONGEST_RUN = 28  # days; longer runs are standing exhibitions and would fill every day
RANGE = re.compile(r"(\d{1,2} \w{3,9} +\d{4})(?: *- *(\d{1,2} \w{3,9} +\d{4}))?")
HINTS = {"cat_concert": "live-music", "cat_xmas": "family-festive", "cat_theatre": "theatre",
         "cat_comedy": "comedy", "cat_festival": "family-festive"}


def to_date(text: str) -> date:
    day, month, year = clean(text).split()
    return datetime.strptime(f"{day} {month[:3]} {year}", "%d %b %Y").date()


def parse_list(html: str) -> list[dict]:
    out = []
    for li in BeautifulSoup(html, "lxml").select("li[class*=prodTypeEVEN]"):
        link = li.select_one(".ProductName a.ProductDetail")
        if not link:
            continue
        runs = []
        for dd in li.select("dd.dates"):
            first = dd.select_one(".datefrom") or dd.select_one(".date")
            last = dd.select_one(".dateto")
            text = first.get_text() if first else dd.get_text(" ")
            m = RANGE.search(clean(text))
            if not m:
                continue
            start = to_date(m[1])
            end = to_date(last.get_text()) if last else start
            hours = dd.select_one(".openingtimesummary")
            runs.append((start, end, hours.get_text(" ") if hours else ""))
        address = li.select_one("address")
        desc = li.select_one(".desc")
        out.append({
            "title": link.get_text(" "), "url": urljoin(URL, link["href"]),
            "address": address.get_text(" ") if address else "",
            "desc": desc.get_text(" ") if desc else "", "runs": runs,
            "hint": next((HINTS[c] for c in li.get("class", []) if c in HINTS), None),
        })
    return out


def parse_hours(html: str) -> list[tuple[date, date, list[str], str]]:
    """Opening tables on an event page: (from, to, weekdays, hours)."""
    out = []
    for table in BeautifulSoup(html, "lxml").select(".openingTimes table"):
        m = RANGE.search(clean(table.get("summary", "")))
        if not m:
            continue
        start, end = to_date(m[1]), to_date(m[2] or m[1])
        for row in table.select("tr.open"):
            cell = row.select_one("td.day")
            hours = " ".join(clean(c.get_text()) for c in row.select("td.times"))
            day_text = clean(cell.get_text()) if cell else ""
            out.append((start, end, weekdays(day_text), hours))
    return out


def price_of(html: str) -> str | None:
    text = " ".join(clean(n.get_text(" ")) for n in BeautifulSoup(html, "lxml").select("[class*=rice]"))
    if re.search(r"free", text, re.I):
        return "Free"
    amounts = [a for a in re.findall(r"£\d+(?:\.\d\d)?", text) if float(a[1:]) > 0]
    return amounts[0] if amounts else None


def expand(item: dict, rows: list, window: Window) -> list[tuple[date, str]]:
    """The days an item is on. Event-page tables win; the list's dates are the fallback."""
    spans = rows or [(a, b, [], hours) for a, b, hours in item["runs"]]
    days: dict[date, str] = {}
    for start, end, names, hours in spans:
        if (end - start).days > LONGEST_RUN:
            continue
        for i in range((end - start).days + 1):
            day = start + timedelta(days=i)
            if end > start and (day.month, day.day) == (12, 25):
                continue  # a date range that happens to span Christmas Day
            if day in window and (not names or day.strftime("%a").lower() in names):
                days.setdefault(day, hours)
    return sorted(days.items())


def fetch(client, window: Window) -> list[Event]:
    items: dict[str, dict] = {}
    for page in range(1, 11):
        found = parse_list(client.get(URL if page == 1 else f"{URL}?p={page}").text)
        fresh = [f for f in found if f["url"] not in items]
        if not fresh:
            break
        items.update((f["url"], f) for f in fresh)
    if not items:
        raise ValueError("no events found; the page layout has changed")
    out = []
    for item in items.values():
        if not any(a <= window.end and b >= window.start and (b - a).days <= LONGEST_RUN
                   for a, b, _ in item["runs"]):
            continue
        page = client.get(item["url"]).text
        for day, hours in expand(item, parse_hours(page), window):
            start, end = parse_time_range(hours)
            out.append(Event(
                title=item["title"], day=day, at=start, end=end_datetime(day, start, end),
                venue=item["address"].split(",")[0], address=item["address"], url=item["url"],
                description=item["desc"], hint=item["hint"], price=price_of(page), source="visit1066",
            ))
    return out
