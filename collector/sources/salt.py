"""Salt Guide newsletter, from its RSS feed. Picks look like:

<strong>Title</strong> · Venue · Area · Tue 15, Thu 17 and Sat 19 Dec · 5pm to 7pm
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from email.utils import parsedate_to_datetime

from bs4 import BeautifulSoup

from ..models import Event, Window, clean, end_datetime, parse_time_range

FEED = "https://saltguide.substack.com/feed"
CONTENT = "{http://purl.org/rss/1.0/modules/content/}encoded"
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
TOKEN = re.compile(r"\b(\d{1,2})\b|\b(" + "|".join(MONTHS) + r")[a-z]*\b|\b(to|until)\b|([–-])", re.I)
IS_DATE = re.compile(r"\b(mon|tue|wed|thu|fri|sat|sun)[a-z]*\s+\d{1,2}\b", re.I)


def parse_dates(text: str, published: date) -> list[date]:
    """'Tue 15, Thu 17 and Sat 19 Dec' or 'Fri 18 to Sun 20 Dec' -> dates."""
    entries: list[list] = []  # [day, month, joined to the previous one by "to"]
    joined = False
    for m in TOKEN.finditer(text):
        if m[1]:
            entries.append([int(m[1]), None, joined])
            joined = False
        elif m[2]:
            month = MONTHS.index(m[2].lower()[:3]) + 1
            for e in entries:
                e[1] = e[1] or month
        else:
            joined = True
    out: list[date] = []
    for day, month, through in entries:
        if not month:
            continue
        year = published.year + (1 if month < published.month - 6 else 0)
        try:
            d = date(year, month, day)
        except ValueError:
            continue
        if through and out and 0 < (d - out[-1]).days <= 28:
            out += [out[-1] + timedelta(days=i) for i in range(1, (d - out[-1]).days)]
        out.append(d)
    return out


def parse_post(html: str, published: date, window: Window, post_url: str) -> list[Event]:
    out = []
    for p in BeautifulSoup(html, "lxml").select("p"):
        strong = p.find("strong")
        if not strong:
            continue
        text = p.get_text("\n")
        head = clean(re.split(r"\n(?=[A-Z][^·]{60,})", text)[0]) if "·" in text else ""
        parts = [s.strip() for s in clean(text).split("·")]
        where = next((i for i, s in enumerate(parts[:6]) if i and IS_DATE.search(s)), None)
        if not head or where is None or where + 1 >= len(parts):
            continue
        title = re.sub(r"^[^\w£“\"'‘(]+", "", parts[0])
        clock = re.match(r"[^A-Z]{0,40}", parts[where + 1])[0]
        start, end = parse_time_range(clock)
        tail = clean(text).rsplit("🏷", 1)
        price = re.search(r"£\d+(?:\.\d\d)?|free", tail[1], re.I) if len(tail) == 2 else None
        link = p.select("a[href]")
        places = parts[1:where]
        for day in parse_dates(parts[where], published):
            if day in window:
                out.append(Event(
                    title=title, day=day, at=start, end=end_datetime(day, start, end),
                    venue=places[0] if places else "", address=", ".join(places[1:]),
                    description=clean(text), price=price[0].capitalize() if price else None,
                    url=link[-1]["href"] if link else post_url, source="salt-guide",
                ))
    return out


def fetch(client, window: Window) -> list[Event]:
    root = ET.fromstring(client.get(FEED).content)
    out = []
    for item in root.iter("item"):
        published = parsedate_to_datetime(item.findtext("pubDate")).date()
        if window.start - timedelta(days=10) <= published <= window.start:
            out += parse_post(item.findtext(CONTENT) or "", published, window, item.findtext("link"))
    return out
