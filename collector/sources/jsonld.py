"""Ticket sites that embed schema.org Event data: Eventbrite, Meetup, Skiddle, AllEvents."""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta

from bs4 import BeautifulSoup

from ..models import Event, Window, clean, end_datetime, parse_iso

log = logging.getLogger(__name__)


def ld_events(html: str) -> list[dict]:
    """Every schema.org Event on a page, unwrapped from lists and ItemLists."""
    found: dict[str, dict] = {}

    def walk(node) -> None:
        if isinstance(node, list):
            for n in node:
                walk(n)
        elif isinstance(node, dict):
            kind = node.get("@type")
            kinds = kind if isinstance(kind, list) else [kind]
            if any(str(k).endswith("Event") for k in kinds) and node.get("startDate"):
                found.setdefault(node.get("url") or node.get("name", ""), node)
            else:
                walk(node.get("itemListElement") or node.get("item") or node.get("@graph") or [])

    for tag in BeautifulSoup(html, "lxml").select('script[type="application/ld+json"]'):
        try:
            walk(json.loads(tag.string or "", strict=False))
        except json.JSONDecodeError:
            continue
    return list(found.values())


def ld_price(offers) -> str | None:
    offers = offers if isinstance(offers, list) else [offers or {}]
    values = []
    for o in offers:
        try:
            values.append(float(o.get("lowPrice") or o.get("price")))
        except (TypeError, ValueError):
            continue
    if not values:
        return None
    low = min(values)
    return f"£{low:.2f}".removesuffix(".00") if low else "Free"


def to_event(e: dict, source: str) -> Event:
    day, at = parse_iso(e["startDate"])
    end = None
    if at and len(e.get("endDate") or "") > 10:
        d, t = parse_iso(e["endDate"])
        finish = datetime.combine(d, t)
        if timedelta(0) < finish - datetime.combine(day, at) < timedelta(hours=14):
            end = finish
    place = e.get("location") or {}
    place = place[0] if isinstance(place, list) and place else place
    place = place if isinstance(place, dict) else {"name": str(place)}
    address = place.get("address") or {}
    if isinstance(address, dict):
        address = ", ".join(str(address[k]) for k in ("streetAddress", "addressLocality", "postalCode")
                            if address.get(k))
    return Event(title=e.get("name", ""), day=day, at=at, end=end, venue=place.get("name") or "",
                 address=address, description=e.get("description") or "", price=ld_price(e.get("offers")),
                 url=e.get("url"), source=source)


def cancelled(e: dict) -> bool:
    return bool(re.search(r"cancel|postpone", str(e.get("eventStatus", "")), re.I))


def skiddle(client, window: Window) -> list[Event]:
    html = client.get("https://www.skiddle.com/whats-on/Hastings/").text
    out = []
    for raw in ld_events(html):
        e = to_event(raw, "skiddle")
        if e.day not in window or cancelled(raw):
            continue
        # "Slady - Blackbox, Hastings - Sunday 20th December 2026" -> "Slady"
        e.title = re.sub(r"\s+-\s+(mon|tues|wednes|thurs|fri|satur|sun)day\b.*$", "", e.title, flags=re.I)
        e.title = re.sub(r"\s+-\s+[^-]*,\s*(hastings|bexhill|st\.? leonards)[^-]*$", "", e.title, flags=re.I)
        out.append(e)
    return out


def meetup(client, window: Window) -> list[Event]:
    html = client.get("https://www.meetup.com/find/gb--e2--hastings/").text
    out = []
    for raw in ld_events(html):
        e = to_event(raw, "meetup")
        if e.day not in window or cancelled(raw) or "Online" in str(raw.get("eventAttendanceMode")):
            continue
        group = clean((raw.get("organizer") or {}).get("name"))
        if not re.search(r"hastings|leonards|1066", f"{group} {e.venue} {e.address}", re.I):
            continue
        if not e.venue:  # the search page leaves the place blank; the event page has it
            try:
                detail = ld_events(client.get(e.url).text)
                if detail:
                    full = to_event(detail[0], "meetup")
                    e.venue, e.address = full.venue, full.address
                    e.description, e.price = full.description, full.price
            except Exception as exc:
                log.warning("meetup detail failed: %s", exc)
        e.description = f"{group}. {e.description}"
        e.hint = "social"
        out.append(e)
    return out


def allevents(client, window: Window) -> list[Event]:
    html = client.get("https://allevents.in/hastings").text
    out = []
    for raw in ld_events(html):
        e = to_event(raw, "allevents")
        if e.day not in window or cancelled(raw):
            continue
        if e.at is None and e.url:  # times are only on the event page
            try:
                detail = next((d for d in ld_events(client.get(e.url).text)
                               if len(d["startDate"]) > 10), None)
                if detail:
                    full = to_event(detail, "allevents")
                    if full.day == e.day:
                        e.at, e.end = full.at, full.end
                        if 2 <= full.at.hour < 6:  # am/pm typos: "3:30am" concerts
                            e.at = e.end = None
            except Exception as exc:
                log.warning("allevents detail failed: %s", exc)
        out.append(e)
    return out


def eventbrite(client, window: Window) -> list[Event]:
    """Eventbrite's page state carries start times that its schema.org data leaves out."""
    out: dict[str, Event] = {}
    for page in range(1, 5):
        html = client.get(
            "https://www.eventbrite.co.uk/d/united-kingdom--hastings/events/"
            + (f"?page={page}" if page > 1 else "")
        ).text
        marker = html.find("__SERVER_DATA__")
        if marker < 0:
            raise ValueError("page data not found; the page layout has changed")
        data, _ = json.JSONDecoder().raw_decode(html[html.index("{", marker):])
        found: list[dict] = []

        def walk(node) -> None:
            if isinstance(node, dict):
                if node.get("start_date") and node.get("name") and "primary_venue" in node:
                    found.append(node)
                    return
                node = list(node.values())
            if isinstance(node, list):
                for n in node:
                    walk(n)

        walk(data)
        before = len(out)
        for e in found:
            if e.get("is_online_event") or e.get("is_cancelled") or e["id"] in out:
                continue
            day, _ = parse_iso(e["start_date"])
            at = parse_iso(f"{day}T{e['start_time']}")[1] if e.get("start_time") else None
            fin = parse_iso(f"{day}T{e['end_time']}")[1] if e.get("end_time") else None
            venue = e.get("primary_venue") or {}
            out[e["id"]] = Event(
                title=e["name"], day=day, at=at, end=end_datetime(day, at, fin),
                venue=venue.get("name") or "",
                address=(venue.get("address") or {}).get("localized_address_display") or "",
                description=e.get("summary") or "", url=e.get("url"), source="eventbrite",
            )
        if len(out) == before:
            break
    return [e for e in out.values() if e.day in window]
