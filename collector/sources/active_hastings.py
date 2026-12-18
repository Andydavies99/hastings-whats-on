"""Active Hastings (council): weekly activities, one search page per activity type."""
from __future__ import annotations

import logging
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..models import Event, Window, end_datetime, parse_time_range
from ..recurrence import DAYS, is_closed, is_festive, occurs

log = logging.getLogger(__name__)
URL = "https://www.hastings.gov.uk/sport_play/getactive/activehastings_listings/"
DEFAULT = "exercise"
BY_TYPE = {
    "dance": "dance",
    "gardening and conservation": "volunteering",
    "mindfulness and wellbeing": "wellbeing",
    "running": "running",
    "walking groups": "hills-walking",
}
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
DAY = re.compile(r"\b(mon|tue|wed|thu|fri|sat|sun)[a-z]*\b", re.I)


def weekdays(text: str) -> list[str]:
    """'Monday and Friday', 'Monday to Friday' -> day keys."""
    found = [m[1].lower() for m in DAY.finditer(text)]
    if len(found) == 2 and re.search(r"day\s*(to|-)\s*[a-z]+day", text, re.I):
        a, b = DAYS.index(found[0]), DAYS.index(found[1])
        if a < b:
            return DAYS[a:b + 1]
    return sorted(set(found), key=DAYS.index)


ONE_OFF = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(" + "|".join(MONTHS) + r")[a-z]*\b", re.I)


def one_off(text: str, window: Window) -> list | None:
    """'Monday 21st December 11am' is a date, not a weekly slot. None = no date given."""
    dates = [(int(m[1]), MONTHS.index(m[2].lower()) + 1) for m in ONE_OFF.finditer(text)]
    return [d for d in window.days() if (d.day, d.month) in dates] if dates else None


def parse_cards(html: str) -> tuple[list[dict], str | None]:
    soup = BeautifulSoup(html, "lxml")
    cards = []
    for box in soup.select("div.ahCont"):
        link = box.select_one("h2.ahHeading a")
        if not link:
            continue
        lines = list(link.stripped_strings)
        snippet = box.select_one(".ahSnippet p") or box.select_one(".ahSnippet")
        info = list(snippet.stripped_strings) if snippet else []
        if info and re.match(r"£|free\b|adult|older|young|famil", info[0], re.I):
            info.insert(0, "")  # no venue given, so the price or audience came first
        cards.append({
            "title": link.get("title") or lines[0],
            "when": " ".join(lines[1:]),
            "venue": info[0] if info else "",
            "price": next((i for i in info[1:] if re.search(r"£|free", i, re.I)), None),
            "url": urljoin(URL, link["href"]),
        })
    following = next(
        (a["href"] for a in soup.select('a[href*="resnext="]')), None
    )
    return cards, urljoin(URL, following) if following else None


def fetch(client, window: Window) -> list[Event]:
    soup = BeautifulSoup(client.get(URL).text, "lxml")
    types = {
        o["value"]: o.get_text(strip=True).lower()
        for o in soup.select("#actCatSelect option") if o["value"] != "-1"
    }
    if not types:
        raise ValueError("activity types not found; the page layout has changed")
    cards: dict[str, dict] = {}
    for value, name in types.items():
        url, seen = f"{URL}?actcat={value}", set()
        while url and url not in seen and len(seen) < 15:
            seen.add(url)
            found, url = parse_cards(client.get(url).text)
            for card in found:
                known = cards.setdefault(card["url"], card | {"hint": DEFAULT})
                if name in BY_TYPE:
                    known["hint"] = BY_TYPE[name]
    out, vague = [], 0
    for card in cards.values():
        days = weekdays(card["when"])
        dated = one_off(card["when"], window)
        start, end = parse_time_range(ONE_OFF.sub(" ", DAY.sub(" ", card["when"])))
        if not days or not start:
            vague += 1  # "Various days and times"
            continue
        for day in window.days() if dated is None else dated:
            if dated is None and (is_closed(day) or not occurs(day, days)):
                continue
            venue, _, postcode = card["venue"].rpartition(" - ")
            out.append(Event(
                title=card["title"], day=day, at=start, end=end_datetime(day, start, end),
                venue=venue or card["venue"], address=postcode, hint=card["hint"],
                price=card["price"], url=card["url"], source="active-hastings",
                recurring=dated is None, verified=dated is not None or not is_festive(day),
            ))
    log.info("active-hastings: %d activities, %d without a fixed day/time", len(cards), vague)
    return out
