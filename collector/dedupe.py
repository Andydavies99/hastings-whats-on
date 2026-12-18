"""Merge the same event reported by several sources."""
from __future__ import annotations

import re
from datetime import datetime
from itertools import groupby

from rapidfuzz import fuzz

from .models import Event

# Earlier sources win when two copies disagree.
PRIORITY = ["regulars", "flyer", "hip", "visit1066", "salt-guide", "eventbrite", "skiddle",
            "meetup", "active-hastings", "allevents"]
NOISE = re.compile(r"\b(the|at|in|on|and|hastings|st|saint|leonards|on sea|sea|live|presents?)\b")


def norm(text: str) -> str:
    text = re.sub(r"['’`]", "", text.lower()).replace("&", " and ")
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", NOISE.sub(" ", text)).strip()


def norm_venue(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\b(inn|pub|bar|hotel|venue)\b", " ", norm(text))).strip()


def same_venue(a: Event, b: Event) -> bool | None:
    """None when either side does not say."""
    va, vb = norm_venue(a.venue), norm_venue(b.venue)
    if not va or not vb:
        return None
    if va.replace(" ", "") == vb.replace(" ", ""):
        return True
    return fuzz.token_set_ratio(va, vb) > 85


def minutes_apart(a: Event, b: Event) -> int | None:
    if a.at is None or b.at is None:
        return None
    return abs((datetime.combine(a.day, a.at) - datetime.combine(a.day, b.at)).total_seconds()) // 60


def same(a: Event, b: Event) -> bool:
    if a.day != b.day:
        return False
    venue, gap = same_venue(a, b), minutes_apart(a, b)
    ta, tb = norm(a.title), norm(b.title)
    score = max(fuzz.ratio(ta, tb), fuzz.token_sort_ratio(ta, tb))
    if a.source == b.source and gap:
        return False  # one source listing two sessions on a day means two sessions
    if venue is False:
        return False
    if venue is None:
        return score > 90 and (gap is None or gap <= 30)
    if "pub-quiz" in a.categories and "pub-quiz" in b.categories:
        return gap is None or gap <= 90
    if score > 85:
        return gap is None or gap <= 120
    # "Slady" and "Slady: Merry Xmas Everybody tour" in one room at about one time
    subset = fuzz.token_set_ratio(ta, tb)
    if a.source == b.source:
        return False
    if gap is None:
        return subset > 85
    if subset > 85 and gap <= 60:
        return True
    # One room, one start time, one kind of event: two write-ups of the same thing.
    return gap <= 15 and subset > 55 and bool(set(a.categories[:1]) & set(b.categories))


def merge(group: list[Event]) -> Event:
    group.sort(key=lambda e: PRIORITY.index(e.source))
    best = group[0]
    for other in group[1:]:
        if best.at is None and other.at is not None:
            best.at, best.end = other.at, other.end
        if best.end is None and other.end and best.at == other.at:
            best.end = other.end
        best.venue = best.venue or other.venue
        best.price = best.price or other.price
        best.url = best.url or other.url
        best.verified = best.verified or other.verified
        best.recurring = best.recurring or other.recurring
        best.screening = best.screening or other.screening
        for c in other.categories:
            if c not in best.categories and len(best.categories) < 3:
                best.categories.append(c)
    return best


def dedupe(events: list[Event]) -> list[Event]:
    out = []
    for _, day in groupby(sorted(events, key=lambda e: e.day), key=lambda e: e.day):
        groups: list[list[Event]] = []
        for e in sorted(day, key=lambda e: PRIORITY.index(e.source)):
            home = next((g for g in groups if any(same(e, x) for x in g)), None)
            home.append(e) if home else groups.append([e])
        out += [merge(g) for g in groups]
    return out
