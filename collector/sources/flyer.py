"""Hastings Flyer: public JSON API behind hastingsflyer.com."""
from __future__ import annotations

from ..models import Event, Window, end_datetime, parse_iso
from ..recurrence import is_closed, is_festive

URL = "https://hastingsflyer.com/wp-json/geodir/v2/events?per_page=100&page={}"
HINTS = {
    "live-music": "live-music", "open-mic-jam": "live-music", "quiz": "pub-quiz",
    "dj-club-night": "electronic", "theatre": "theatre", "karaoke": "fun", "food": "fun",
}


def parse(items: list[dict], window: Window) -> list[Event]:
    out = []
    for e in items:
        if not (e.get("start_date") or {}).get("raw"):
            continue  # listed without a date
        slugs = [c.get("slug") for c in e.get("post_category") or []]
        linked = ((e.get("linked_posts") or {}).get("linked_to") or {}).get("gd_place") or []
        venue = linked[0].get("title", "") if linked else ""
        address = ", ".join(str(e[k]) for k in ("street", "city", "zip") if e.get(k))
        price = e.get("price")
        price = price.get("rendered") if isinstance(price, dict) else price
        if (e.get("free_entry") or {}).get("raw") == "1":
            price = "Free"
        elif price and str(price).replace(".", "").isdigit():
            price = f"£{price}"
        # A repeating event comes back as one item per date, each also carrying the
        # whole series in event_schedules, so only the item's own date counts.
        day, _ = parse_iso(e["start_date"]["raw"])
        repeats = len(e.get("event_schedules") or []) > 1
        if day not in window or (repeats and is_closed(day)):
            continue
        at = end = None
        start = (e.get("start_time") or {}).get("raw")
        # The API fills a missing time with 00:00.
        if e.get("all_day") != "1" and start and start != "00:00":
            _, at = parse_iso(f"{day}T{start}")
            finish = (e.get("end_time") or {}).get("raw")
            if finish and finish != "00:00":
                end = end_datetime(day, at, parse_iso(f"{day}T{finish}")[1])
        out.append(Event(
            title=e["title"]["rendered"], day=day, at=at, end=end, venue=venue, address=address,
            description=f"{e.get('strapline') or ''} {e['content']['rendered']}",
            hint=next((HINTS[s] for s in slugs if s in HINTS), None),
            price=str(price) if price else None, url=e["link"], source="flyer",
            screening="film" in slugs, recurring=repeats, verified=not (repeats and is_festive(day)),
        ))
    return out


def fetch(client, window: Window) -> list[Event]:
    out, page, pages = [], 1, 1
    while page <= min(pages, 12):
        r = client.get(URL.format(page))
        pages = int(r.headers.get("X-WP-TotalPages", 1))
        out += parse(r.json(), window)
        page += 1
    return out
