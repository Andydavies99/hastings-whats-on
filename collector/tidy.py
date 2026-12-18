"""Clean up names before comparing and publishing events."""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from rapidfuzz import fuzz

from .models import Event

# Addresses some sources give in place of the name everyone uses.
VENUE_ALIASES = [
    (r"^39a high st", "Electric Palace"),
    (r"^74 norman r", "Mike's Shop"),
    (r"^18 laton r", "Laton Ash Dance Centre"),
    (r"^mikes?$|^mike[’']?s shop$", "Mike's Shop"),
    (r"^black ?box( hastings)?$", "Blackbox"),
    (r"^stag inn$", "The Stag Inn"),
    (r"^the jenny lind( inn)?$", "The Jenny Lind"),
]
DATE_SUFFIX = re.compile(r"\s*[-–]\s*\d{1,2}\s+[A-Z][a-z]+\s+20\d\d\s*$")
POSTCODE_SUFFIX = re.compile(r"[\s,-]*\bTN\s?\d\d\s*\d[A-Z]{2}\b.*$", re.I)
AT = re.compile(r"\s+(?:live\s+)?(?:at|@)\s+(?:the\s+)?([^@]+?)\s*$", re.I)


def plain(text: str) -> str:
    text = re.sub(r"['’]", "", text.lower())
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]|\b(the|inn|pub|bar|hastings)\b", " ", text)).strip()


def tidy(e: Event) -> None:
    for rx, name in VENUE_ALIASES:
        if re.search(rx, e.venue, re.I):
            e.venue = name
            break
    if e.venue and e.venue.isupper() and len(e.venue) > 5:
        e.venue = re.sub(r"[A-Za-z]+(['’][A-Za-z]+)?", lambda m: m[0].capitalize(), e.venue)
    e.venue = POSTCODE_SUFFIX.sub("", e.venue) or e.venue
    e.title = DATE_SUFFIX.sub("", e.title)
    # "10am to 4am" is an am/pm slip by the organiser; better no time than a wrong one.
    if e.at and e.end and e.at.hour < 12 and e.end - datetime.combine(e.day, e.at) > timedelta(hours=14):
        e.at = e.end = None
    # "Quiz Night at The Pig" with venue "The Pig" -> "Quiz Night"
    m = AT.search(e.title)
    if m and e.venue and m.start() > 3:
        tail = re.sub(r"\s*[-,].*$", "", m[1])
        a, b = plain(tail), plain(e.venue)
        if a and b and fuzz.token_set_ratio(a, b) > 85:
            e.title = e.title[:m.start()].strip(" -–,")
