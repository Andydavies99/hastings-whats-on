from datetime import date, datetime, time
from pathlib import Path

import pytest

from collector import categories, regulars
from collector.__main__ import publishable
from collector.areas import place
from collector.categories import by_rules, mark_screening
from collector.dedupe import dedupe
from collector.models import Event, Window, parse_iso, parse_time_range
from collector.recurrence import occurs
from collector.sources import active_hastings, flyer, hip, salt, visit1066
from collector.tidy import tidy

W = Window(date(2026, 12, 18))


def ev(title, at="19:30", venue="The Pig", source="flyer", day=date(2026, 12, 19), **kw):
    return Event(title=title, day=day, at=time.fromisoformat(at) if at else None, venue=venue, source=source, **kw)


def test_window_is_fourteen_days():
    assert len(W.days()) == 14 and W.end == date(2026, 12, 31)


@pytest.mark.parametrize("text,start,end", [
    ("Wednesday 1pm to 2pm", "13:00", "14:00"),
    ("1.30pm to 3.30pm", "13:30", "15:30"),
    ("5 to 7pm", "17:00", "19:00"),
    ("11 to 1pm", "11:00", "13:00"),
    ("10am to 12 noon", "10:00", "12:00"),
    ("12:00 - 16:00", "12:00", "16:00"),
    ("7:30pm", "19:30", None),
    ("Various days and times", None, None),
])
def test_times(text, start, end):
    want = tuple(time.fromisoformat(x) if x else None for x in (start, end))
    assert parse_time_range(text) == want


def test_utc_becomes_london_in_summer():
    assert parse_iso("2026-07-01T18:00:00Z") == (date(2026, 7, 1), time(19, 0))


def test_recurrence():
    wed = date(2026, 12, 30)
    assert occurs(wed, ["wed"], "fortnightly", anchor=date(2026, 12, 16))
    assert not occurs(date(2026, 12, 23), ["wed"], "fortnightly", anchor=date(2026, 12, 16))
    assert occurs(date(2027, 1, 4), ["mon"], "monthly", nth=1)
    assert not occurs(date(2027, 1, 11), ["mon"], "monthly", nth=1)
    assert occurs(date(2027, 1, 25), ["mon"], "monthly", nth=-1)


def test_regulars_file_is_valid_and_skips_christmas():
    assert regulars.load()
    out = regulars.expand(W)
    assert out and not [e for e in out if e.day in (date(2026, 12, 25), date(2026, 12, 26))]


def test_ten_pubs_have_a_quiz_every_ordinary_week():
    week = [e for e in regulars.expand(Window(date(2027, 2, 1))) if e.day < date(2027, 2, 8)]
    assert len({e.venue for e in week if "pub-quiz" in e.categories}) >= 10


def test_active_hastings_dated_entry_is_not_weekly():
    assert active_hastings.one_off("Monday 21st December 11am to 3pm", W) == [date(2026, 12, 21)]
    assert active_hastings.one_off("Monday 11am to 3pm", W) is None
    assert active_hastings.weekdays("Monday to Wednesday 9am") == ["mon", "tue", "wed"]


def test_flyer_uses_each_items_own_date():
    def item(day):
        slot = {"start_date": {"raw": day}, "start_time": {"raw": "19:00"}, "end_time": {"raw": "00:00"}}
        return {"title": {"rendered": f"Open Mic - {day}"}, "content": {"rendered": ""}, "link": "https://x.test",
                "post_category": [], "event_schedules": [slot, slot], **slot}
    undated = item("2026-12-23") | {"start_date": None}
    out = flyer.parse([undated, item("2026-12-23"), item("2026-12-30"), item("2027-01-06")], W)
    assert [e.day.day for e in out] == [23, 30]
    assert out[0].end is None and out[0].recurring


def test_hip_weekly_calendar_entry():
    ics = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:x
X-WR-CALNAME:Events & Activities
BEGIN:VEVENT
UID:1
SUMMARY:Pub Quiz
LOCATION:The Dolphin Inn\\, 11-12 Rock-a-Nore Rd\\, Hastings TN34 3DW\\, UK
DTSTART;TZID=Europe/London:20260903T193000
DTEND;TZID=Europe/London:20260903T213000
RRULE:FREQ=WEEKLY;UNTIL=20270901T000000Z
END:VEVENT
END:VCALENDAR
"""
    out = hip.read_calendar(ics, W)
    assert [(e.day.day, e.at, e.venue) for e in out] == [
        (24, time(19, 30), "The Dolphin Inn"), (31, time(19, 30), "The Dolphin Inn")]


def test_salt_guide_dates():
    pub = date(2026, 12, 13)
    assert [d.day for d in salt.parse_dates("Tue 15, Thu 17 and Sat 19 Dec", pub)] == [15, 17, 19]
    assert [d.day for d in salt.parse_dates("Fri 18 to Sun 20 Dec", pub)] == [18, 19, 20]
    assert salt.parse_dates("Sat 2 Jan", pub) == [date(2027, 1, 2)]


def test_visit1066_dates_and_christmas_day():
    assert visit1066.to_date("11 July 2027") == date(2027, 7, 11)
    item = {"runs": [(date(2026, 12, 24), date(2026, 12, 27), "")]}
    assert [d.day for d, _ in visit1066.expand(item, [], W)] == [24, 26, 27]


@pytest.mark.parametrize("venue,address,trusted,ok", [
    ("The Piper", "1 Norman Rd, TN38 0EG", False, True),
    ("Battle Memorial Hall", "Battle TN33 0AQ", True, False),
    ("De La Warr Pavilion", "Bexhill-on-Sea TN40 1DP", False, True),
    ("The London Trader", "", True, True),
    ("Somewhere", "", False, False),
    ("The Royal Albert", "293 Battle Rd, Hastings TN37 7AN", True, True),
    ("Concorde 2", "Brighton, BN2 1EN", True, False),
])
def test_area(venue, address, trusted, ok):
    assert place(ev("x", venue=venue, address=address), trusted) is ok


def test_bexhill_in_title_is_dropped():
    assert not place(ev("Jam Night at The Town House, Bexhill", venue="The Town House"), True)


@pytest.mark.parametrize("title,want", [
    ("Quiz Night", "pub-quiz"), ("LTA Walking Tennis", "exercise"), ("Repair Café", "making"),
    ("Sunday Seafront Walk", "hills-walking"), ("Life Drawing", "art-classes"),
    ("Chair yoga with Zowie", "wellbeing"), ("This Woman Runs Hastings", "running"),
])
def test_rules(title, want):
    assert by_rules(ev(title))[0] == want


def test_tractor_run_is_not_running():
    assert "running" not in by_rules(ev("Christmas Lights Tractor Run"))


def test_band_name_does_not_become_exercise():
    assert by_rules(ev("The Swimming Pools", hint="live-music")) == ["live-music"]


@pytest.mark.parametrize("title,venue,flag,dropped", [
    ("The Apartment", "Electric Palace", True, True),
    ("Fright Night: Gremlins", "Electric Palace", False, True),
    ("The Apartment + director Q&A", "Electric Palace", True, False),
    ("Christmas Film Quiz", "Electric Palace", True, False),
    ("Hastings Punk Choir", "Electric Palace", False, False),
    ("Film Talk: Women in Horror", "Hastings Contemporary", False, False),
])
def test_cinema(title, venue, flag, dropped):
    e = ev(title, venue=venue, screening=flag)
    mark_screening(e)
    assert e.screening is dropped


def test_dedupe():
    a = ev("Quiz Night at The Pig", "20:00", categories=["pub-quiz"])
    b = ev("Quiz Night", "20:00", source="regulars", categories=["pub-quiz"], price="£2")
    c = ev("King Reverend", "20:00", source="hip", categories=["live-music"])
    tidy(a)
    assert a.title == "Quiz Night"
    out = dedupe([a, b, c])
    assert len(out) == 2 and next(e for e in out if "pub-quiz" in e.categories).price == "£2"


def test_postcode_is_trimmed_from_venue():
    e = ev("x", venue="Play Sport Fitness Hub - TN34 2AX")
    tidy(e)
    assert e.venue == "Play Sport Fitness Hub"


def test_implausible_hours_are_dropped():
    e = ev("Burlesque", "10:00", end=datetime(2026, 12, 20, 4, 0))
    tidy(e)
    assert e.at is None and e.end is None


def test_two_sessions_from_one_source_stay_apart():
    assert len(dedupe([ev("Panto", "14:00"), ev("Panto", "18:00")])) == 2


def test_matinee_and_evening_are_both_published():
    rows = publishable([ev("Panto", "14:00"), ev("Panto", "18:00")])
    assert len({r["id"] for r in rows}) == 2


def test_different_venues_stay_apart():
    assert len(dedupe([ev("Open Mic", venue="The Piper"), ev("Open Mic", venue="The Jenny Lind", source="hip")])) == 2


def test_unmatched_events_fall_back_without_a_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    e = ev("Zzyzx")
    categories.categorise([e])
    assert e.categories == ["fun"]


def test_unsafe_links_are_dropped():
    assert ev("x", url="javascript:alert(1)").url is None


def test_run_in_a_blurb_is_not_running():
    assert by_rules(ev("Tiny Tots", description="Run by volunteers, runs weekly.")) != ["running"]
    assert by_rules(ev("Monday Club", description="A friendly running club.")) == ["running"]


def test_category_keys_used_by_rules_exist():
    assert {k for k, _ in categories.RULES} <= set(categories.CATEGORIES)
    assert Path(regulars.PATH).exists()
