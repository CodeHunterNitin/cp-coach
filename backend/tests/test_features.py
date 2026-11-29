from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from app import plan as planmod
from app import srs
from app.extras import expected_minutes, hints_for, solution_url
from app.guides import GUIDES
from app.report import week_bounds, weekly_report
from app.resources import TAG_RESOURCES

from .conftest import cf, cses, sub

TODAY = date(2026, 11, 26)  # a Thursday


# ---------------------------------------------------------------- spaced repetition
def test_srs_schedule_grows_and_resets() -> None:
    s, due = srs.new_card(TODAY)
    assert due == TODAY + timedelta(days=1)
    s, due = srs.grade(s, "good", TODAY)
    assert s.interval_days == 3 and due == TODAY + timedelta(days=3)
    s, due = srs.grade(s, "good", TODAY)
    assert s.interval_days == 7
    s, due = srs.grade(s, "good", TODAY)
    assert s.interval_days == round(7 * 2.5)
    s, due = srs.grade(s, "again", TODAY)
    assert s.interval_days == 1 and s.reps == 0 and s.lapses == 1 and s.ease == 2.3
    for _ in range(20):
        s, due = srs.grade(s, "again", TODAY)
    assert s.ease == srs.MIN_EASE
    e, _ = srs.grade(srs.Schedule(), "easy", TODAY)
    assert e.interval_days == 5 and e.ease > srs.START_EASE
    big = srs.Schedule(ease=3.0, interval_days=300, reps=9)
    assert srs.grade(big, "easy", TODAY)[0].interval_days == 365  # capped at a year


# ---------------------------------------------------------------- hints / time / solutions
def test_hints_are_three_and_deterministic() -> None:
    p = cf("1500C", 1500, ["dp", "greedy"])
    h1, h2 = hints_for(p), hints_for(p)
    assert len(h1) == 3 and h1 == h2
    assert all(isinstance(h, str) and len(h) > 20 for h in h1)
    assert "O(n" in h1[2]
    unknown = hints_for(cf("1A", 900, ["*special"]))
    assert len(unknown) == 3


def test_every_resource_tag_has_hints_or_generic() -> None:
    for tag in TAG_RESOURCES:
        assert len(hints_for(cf("7A", 1200, [tag]))) == 3


def test_expected_minutes() -> None:
    assert expected_minutes(1200, 1200) == 20
    assert expected_minutes(1450, 1200) == 40
    assert expected_minutes(700, 1500) == 5
    assert expected_minutes(3500, 800) == 150
    assert expected_minutes(None, 1200) is None


def test_solution_links() -> None:
    assert "editorial" in solution_url(cf("1900A", 800, []))
    assert "CSES" in solution_url(cses("1068", 800, [], "Introductory Problems", 1)).replace("+", " ")


def test_guides_complete() -> None:
    assert len(GUIDES) >= 20
    for tag, g in GUIDES.items():
        assert g["summary"] and g["key_ideas"] and g["pitfalls"] and g["recognise"]
        assert all(url.startswith("https://") for _, url in g["resources"])


# ---------------------------------------------------------------- contests / plan
def test_contest_classification() -> None:
    assert planmod.contest_kind("Codeforces Round 1134 (Div. 4)") == "Div. 4"
    assert planmod.contest_kind("Educational Codeforces Round 197 (Rated for Div. 2)") == "Educational"
    assert planmod.contest_kind("Codeforces Round 999 (Div. 1 + Div. 2)") == "Div. 1 + 2"
    assert planmod.rated_for("Codeforces Round 1134 (Div. 4)", 1100)
    assert not planmod.rated_for("Codeforces Round 1134 (Div. 4)", 1500)
    assert planmod.rated_for("Educational Codeforces Round 197 (Rated for Div. 2)", 1800)
    assert not planmod.rated_for("Educational Codeforces Round 197 (Rated for Div. 2)", 2200)
    assert not planmod.rated_for("Kotlin Heroes: Episode 15", 1500)
    assert planmod.rated_for("Codeforces Round 990 (Div. 1)", 2000)


def test_plan_and_calendar() -> None:
    hist = [{"oldRating": 1000 + 20 * i, "newRating": 1000 + 20 * (i + 1)} for i in range(5)]
    up = [{"id": 1, "name": "Round (Div. 2)", "start": 100, "rated_for_you": True},
          {"id": 2, "name": "Kotlin Heroes", "start": 200, "rated_for_you": False},
          {"id": 3, "name": "Round (Div. 3)", "start": 300, "rated_for_you": True}]
    p = planmod.build_plan(1100, 1400, hist, up)
    assert p["gap"] == 300 and p["avg_gain"] == 25.0 and p["contests_needed"] == 12
    assert [m["contest_id"] for m in p["milestones"]] == [1, 3]
    assert p["milestones"][1]["projected_rating"] == 1150
    assert planmod.default_target(1146) == 1200 and planmod.default_target(3500) == 3600
    url = planmod.calendar_url("Round", 1797258900, 7200, 2293)
    assert url.startswith("https://calendar.google.com/") and "dates=" in url
    ics = planmod.ics("Round, Div. 2", 1797258900, 7200, 2293, 30)
    assert "BEGIN:VEVENT" in ics and "TRIGGER:-PT30M" in ics and "Round\\, Div. 2" in ics


# ---------------------------------------------------------------- weekly report
def _ts(d: date, hour: int = 12) -> int:
    return int(datetime(d.year, d.month, d.day, hour, tzinfo=timezone.utc).timestamp())


def test_week_bounds() -> None:
    assert week_bounds(TODAY) == (date(2026, 11, 23), date(2026, 11, 29))
    assert week_bounds(TODAY, 1) == (date(2026, 11, 16), date(2026, 11, 22))


def test_weekly_report_counts() -> None:
    mon = date(2026, 11, 23)
    subs = [
        sub(1, "A", ["dp"], 1500, "WRONG_ANSWER", _ts(mon)),
        sub(1, "A", ["dp"], 1500, "OK", _ts(mon, 13)),
        sub(2, "B", ["greedy"], 1100, "OK", _ts(mon + timedelta(days=2))),
        sub(3, "C", ["math"], 1200, "OK", _ts(mon - timedelta(days=3))),       # last week
        sub(2, "B", ["greedy"], 1100, "OK", _ts(mon + timedelta(days=3))),     # repeat AC: not double counted
    ]
    ticked = [(cses("1633", 1000, ["dp"], "Dynamic Programming", 1), datetime(2026, 11, 24, 9))]
    hist = [{"contestName": "Round X", "rank": 500, "oldRating": 1180, "newRating": 1210, "ratingUpdateTimeSeconds": _ts(mon + timedelta(days=1))}]
    snaps = {date(2026, 11, 20): {"dp": 0.8, "greedy": 0.4}, date(2026, 11, 26): {"dp": 0.6, "greedy": 0.45}}
    r = weekly_report(subs, ticked, hist, snaps, 1200, ["dp", "graphs"], mon, mon + timedelta(days=6))
    assert (r["solved_cf"], r["solved_cses"], r["solved_total"], r["prev_total"]) == (2, 1, 3, 1)
    assert r["submissions"] == 4 and r["accept_rate"] == 0.75
    assert r["active_days"] == 3 and sum(d["count"] for d in r["daily"]) == 3
    assert r["by_band"] == {"below": 1, "at": 1, "above": 1}
    assert r["hardest"]["id"] == "1A" and r["rating_change"] == 30
    assert r["improved"][0]["tag"] == "dp" and r["worsened"][0]["tag"] == "greedy"
    assert r["next_focus"] == ["dp", "graphs"] and r["target_next_week"] == 7
    assert any("200%" in h for h in r["highlights"])
