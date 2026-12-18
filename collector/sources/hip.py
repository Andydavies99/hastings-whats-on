"""Hastings Independent Press: the public Google Calendars behind its listings page."""
from __future__ import annotations

import base64
import logging
import re
from datetime import date, datetime, timedelta, timezone
from urllib.parse import parse_qs, quote

import icalendar
import recurring_ical_events

from ..models import Event, Window, clean, to_london
from ..recurrence import is_closed, is_festive

log = logging.getLogger(__name__)
PAGE = "https://www.hastingsindependentpress.co.uk/listings/"
HINTS = {"music": "live-music", "performance": "theatre", "art": "art-classes"}
STALE = timedelta(days=365)


def calendar_ids(html: str) -> list[str]:
    m = re.search(r'calendar\.google\.com/calendar/embed\?([^"]+)', html)
    if not m:
        raise ValueError("no embedded Google Calendar on the listings page")
    query = m[1].replace("&amp;", "&").replace("&#038;", "&")
    out = []
    for src in parse_qs(query).get("src", []):
        out.append(src if "@" in src else
                   base64.urlsafe_b64decode(src + "=" * (-len(src) % 4)).decode())
    return out


def split_location(location: str) -> tuple[str, str]:
    """'The Crown, 64-66 All Saints' St, Hastings TN34 3BN, UK' -> venue, full address."""
    parts = [p.strip() for p in location.split(",") if p.strip()]
    if not parts:
        return "", ""
    venue = parts[0]
    if re.match(r"^\d+[\d\s–-]*$", venue) and len(parts) > 1:
        venue = f"{venue} {parts[1]}"
    return venue, location


def read_calendar(text: str, window: Window) -> list[Event]:
    cal = icalendar.Calendar.from_ical(text)
    name = str(cal.get("X-WR-CALNAME", "")).strip().lower()
    endless = {}  # uid -> last edit, for repeating entries with no end date
    for item in cal.walk("VEVENT"):
        rule = item.get("RRULE")
        if rule:
            stamp = item.get("LAST-MODIFIED")
            open_ended = not rule.get("UNTIL") and not rule.get("COUNT")
            endless[str(item.get("UID"))] = stamp.dt if open_ended and stamp else None
    now = datetime.now(timezone.utc)
    out = []
    for item in recurring_ical_events.of(cal, skip_bad_series=True).between(
        window.start, window.end + timedelta(days=1)
    ):
        if str(item.get("STATUS", "")).upper() == "CANCELLED" or not item.get("SUMMARY"):
            continue
        start = item["DTSTART"].dt
        all_day = not isinstance(start, datetime)
        local = None if all_day else to_london(start)
        day = start if all_day else local.date()
        finish = item.get("DTEND")
        if all_day and finish and isinstance(finish.dt, date) and (finish.dt - day).days > 28:
            continue  # long-running exhibition
        days = [day]
        if all_day and finish:
            days = [day + timedelta(days=i) for i in range(max(1, (finish.dt - day).days))]
        uid = str(item.get("UID"))
        repeats = uid in endless
        edited = endless.get(uid)
        stale = bool(edited and now - edited > STALE)
        venue, address = split_location(str(item.get("LOCATION") or ""))
        notes = str(item.get("DESCRIPTION") or "")
        link = re.search(r'https?://[^\s"<>]+', notes)
        price = re.search(r"£\s?\d+(?:\.\d\d)?|\bfree(?: entry)?\b", clean(notes), re.I)
        for d in days:
            if d not in window or (repeats and is_closed(d)):
                continue
            end = None
            if not all_day and finish and isinstance(finish.dt, datetime):
                end = to_london(finish.dt)
                if end <= local or end - local > timedelta(hours=14):
                    end = None
            out.append(Event(
                title=str(item["SUMMARY"]), day=d, at=None if all_day else local.time(), end=end,
                venue=venue, address=address, description=notes, hint=HINTS.get(name),
                price=price[0] if price else None, url=link[0] if link else PAGE, source="hip",
                recurring=repeats, verified=not (repeats and (stale or is_festive(d))),
                screening=name == "cinema",
            ))
    return out


def fetch(client, window: Window) -> list[Event]:
    ids = calendar_ids(client.get(PAGE).text)
    out, failed = [], []
    for cid in ids:
        url = f"https://calendar.google.com/calendar/ical/{quote(cid)}/public/basic.ics"
        try:
            out += read_calendar(client.get(url, owner_approved=True).text, window)
        except Exception as exc:  # one broken calendar should not lose the other six
            log.warning("hip calendar %s failed: %s", cid[:12], exc)
            failed.append(exc)
    if failed and len(failed) == len(ids):
        raise failed[0]
    return out
