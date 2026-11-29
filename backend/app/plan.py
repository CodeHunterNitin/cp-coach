"""Rating target plan tied to upcoming Codeforces contests, plus calendar helpers. Pure functions."""
from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlencode

UNRATED_HINTS = ("kotlin", "april fools", "unrated", "challenge", "marathon", "testing round", "huawei", "icpc")


def contest_kind(name: str) -> str:
    n = name.lower()
    if "educational" in n:
        return "Educational"
    if "div. 1 + div. 2" in n or "div. 1+2" in n or "global" in n:
        return "Div. 1 + 2"
    for d in ("div. 4", "div. 3", "div. 2", "div. 1"):
        if d in n:
            return d.title()
    return "Other"


def rated_for(name: str, rating: int) -> bool:
    """Best-effort: is this contest rated for someone with this rating? Based on the contest name."""
    n = name.lower()
    if any(h in n for h in UNRATED_HINTS):
        return False
    kind = contest_kind(name)
    if kind == "Div. 4":
        return rating < 1400
    if kind == "Div. 3":
        return rating < 1600
    if kind in ("Div. 2", "Educational"):
        return rating < 2100
    if kind == "Div. 1":
        return rating >= 1900
    if kind == "Div. 1 + 2":
        return True
    return "rated" in n and "unrated" not in n


def _gcal_date(dt: datetime) -> str:
    return dt.strftime("%Y%m%dT%H%M%SZ")


def calendar_url(name: str, start: int, duration: int, contest_id: int) -> str:
    s = datetime.fromtimestamp(start, tz=timezone.utc)
    e = s + timedelta(seconds=duration)
    q = {
        "action": "TEMPLATE",
        "text": name,
        "dates": f"{_gcal_date(s)}/{_gcal_date(e)}",
        "details": f"https://codeforces.com/contests/{contest_id}\nAdded from CP Coach",
    }
    return "https://calendar.google.com/calendar/render?" + urlencode(q)


def ics(name: str, start: int, duration: int, contest_id: int, minutes_before: int, now: datetime | None = None) -> str:
    """An .ics calendar event with an alarm `minutes_before` the start."""
    now = now or datetime.now(timezone.utc)
    s = datetime.fromtimestamp(start, tz=timezone.utc)
    e = s + timedelta(seconds=duration)
    safe = name.replace(",", "\\,").replace(";", "\\;")
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//CP Coach//Contest reminder//EN", "CALSCALE:GREGORIAN",
        "BEGIN:VEVENT",
        f"UID:cf-contest-{contest_id}@cp-coach",
        f"DTSTAMP:{_gcal_date(now)}",
        f"DTSTART:{_gcal_date(s)}",
        f"DTEND:{_gcal_date(e)}",
        f"SUMMARY:{safe}",
        f"URL:https://codeforces.com/contests/{contest_id}",
        f"DESCRIPTION:https://codeforces.com/contests/{contest_id}",
        "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{safe} starts in {minutes_before} minutes",
        f"TRIGGER:-PT{int(minutes_before)}M", "END:VALARM",
        "END:VEVENT", "END:VCALENDAR",
    ]
    return "\r\n".join(lines) + "\r\n"


def average_gain(history: list[dict[str, Any]], last: int = 10) -> float:
    """Mean positive rating change over the last `last` contests (35 if there's too little history)."""
    deltas = [h["newRating"] - h["oldRating"] for h in history[-last:]]
    gains = [d for d in deltas if d > 0]
    if len(deltas) < 3 or not gains:
        return 35.0
    # expected net gain per contest when practising: positive mean, damped by how often you lose rating
    return max(15.0, sum(gains) / len(gains) * len(gains) / len(deltas) + 5)


def default_target(rating: int) -> int:
    for t in (1200, 1400, 1600, 1900, 2100, 2300, 2400, 2600, 3000):
        if rating < t:
            return t
    return rating + 100


def build_plan(rating: int, target: int, history: list[dict[str, Any]], upcoming: list[dict[str, Any]]) -> dict[str, Any]:
    gap = max(0, target - rating)
    gain = average_gain(history)
    needed = math.ceil(gap / gain) if gap else 0
    rated_upcoming = [c for c in upcoming if c["rated_for_you"]]
    milestones = []
    projected = rating
    for c in rated_upcoming[:6]:
        projected = min(target, projected + round(gain)) if gap else projected
        milestones.append({"contest_id": c["id"], "name": c["name"], "start": c["start"], "projected_rating": projected})
    lo, hi = rating, max(rating + 200, target + 100)
    weekly = [
        {"label": f"Core practice at {rating}–{rating + 100}", "count": 6},
        {"label": f"Stretch problems at {rating + 200}–{max(rating + 300, hi)}", "count": 3},
        {"label": "Upsolve the first unsolved problem of each contest", "count": 2},
        {"label": "Spaced-repetition reviews (Review page)", "count": 3},
    ]
    checklist = [
        "2–3 days before: do a virtual contest of the same division and upsolve one problem",
        f"Day before: 3 quick warm-ups rated {max(800, rating - 200)}–{rating}, then rest",
        "During: read A–C first, solve in order, check edge cases before submitting",
        "Within 24 h after: upsolve the next problem you couldn't solve (it lands in your Upsolve queue)",
    ]
    return {
        "target": target,
        "gap": gap,
        "avg_gain": round(gain, 1),
        "contests_needed": needed,
        "practice_band": [lo, hi],
        "weekly_targets": weekly,
        "milestones": milestones,
        "checklist": checklist,
    }
