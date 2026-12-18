"""Run every source and write data/events.json and data/run_log.json.

    python -m collector [--out data] [--date YYYY-MM-DD]
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

from . import regulars
from .areas import place
from .categories import CATEGORIES, categorise, mark_screening
from .dedupe import dedupe
from .http import Client
from .models import LONDON, LOOKAHEAD_DAYS, WINDOW_DAYS, Event, Window, event_id
from .sources import SOURCES
from .tidy import tidy

log = logging.getLogger("collector")


def carried_over(old: dict, source: str, window: Window) -> list[dict]:
    """Last week's events from a source that failed today, if still to come."""
    return [e for e in old.get("events", [])
            if e.get("source") == source and date.fromisoformat(e["start"][:10]) in window]


def publishable(events: list[Event]) -> list[dict]:
    """JSON rows with unique ids: a second session of the same thing that day
    (matinee and evening) gets its start time added to the id."""
    rows: dict[str, dict] = {}
    for e in events:
        row = e.to_json()
        if row["id"] in rows:
            row["id"] = event_id(row["id"] + row["start"])
        rows[row["id"]] = row
    return list(rows.values())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("data"))
    ap.add_argument("--date", type=date.fromisoformat, default=datetime.now(LONDON).date())
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s", stream=sys.stderr)

    window = Window(args.date, WINDOW_DAYS + LOOKAHEAD_DAYS)
    target = args.out / "events.json"
    old = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
    client = Client()
    report: dict[str, dict] = {}
    kept: list[Event] = regulars.expand(window)
    report["regulars"] = {"status": "ok", "found": len(kept), "kept": len(kept)}
    stale: list[dict] = []

    for name, fetch, trusted in SOURCES:
        began = time.monotonic()
        try:
            found = [e for e in fetch(client, window) if e.title and e.day in window]
            local = [e for e in found if place(e, trusted)]
            kept += local
            report[name] = {"status": "ok", "found": len(found), "kept": len(local)}
            if not found:
                report[name]["status"] = "empty"
        except Exception as exc:
            log.exception("%s failed", name)
            reused = carried_over(old, name, window)
            stale += reused
            report[name] = {"status": "error", "error": f"{type(exc).__name__}: {exc}"[:300],
                            "found": 0, "kept": 0, "reused_from_last_run": len(reused)}
        report[name]["seconds"] = round(time.monotonic() - began, 1)
        log.info("%s: %s", name, report[name])

    for e in kept:
        tidy(e)
        mark_screening(e)
    methods = categorise(kept)
    merged = dedupe(kept)
    final = [e for e in merged if not e.screening]
    rows = publishable(final)
    ids = {r["id"] for r in rows}
    rows += [r for r in stale if r["id"] not in ids]
    rows.sort(key=lambda r: (r["start"][:10], len(r["start"]) == 10, r["start"], r["title"]))

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "run_log.json").write_text(json.dumps({
        "generated_at": now, "sources": report, "categorised_by": methods,
        "duplicates_merged": len(kept) - len(merged),
        "cinema_screenings_dropped": len(merged) - len(final), "published": len(rows),
        "per_day": dict(sorted(Counter(r["start"][:10] for r in rows).items())),
        "per_category": dict(Counter(c for r in rows for c in r["categories"]).most_common()),
    }, indent=2) + "\n", encoding="utf-8")

    if not any(v["status"] == "ok" for k, v in report.items() if k != "regulars"):
        log.error("every source failed; leaving the previous events.json in place")
        return 1
    target.write_text(json.dumps({
        "generated_at": now, "window_start": window.start.isoformat(),
        "window_end": Window(args.date).end.isoformat(), "categories": CATEGORIES, "events": rows,
    }, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    log.info("wrote %d events", len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
