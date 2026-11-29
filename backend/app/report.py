"""Weekly report: what you solved this week, how it compares, and what to focus on next. Pure functions."""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta, timezone
from typing import Any

from .sources.base import Problem
from .sources.codeforces import cf_problem_id, cf_problem_url


def week_bounds(today: date, weeks_ago: int = 0) -> tuple[date, date]:
    """Monday..Sunday (inclusive) of the week `weeks_ago` weeks before the current one."""
    start = today - timedelta(days=today.weekday()) - timedelta(weeks=weeks_ago)
    return start, start + timedelta(days=6)


def _d(ts: int) -> date:
    return datetime.fromtimestamp(ts, tz=timezone.utc).date()


def weekly_report(
    submissions: list[dict[str, Any]],
    cses_solved: list[tuple[Problem, datetime]],
    rating_history: list[dict[str, Any]],
    snapshots: dict[date, dict[str, float]],
    rating: int,
    weak_tags: list[str],
    start: date,
    end: date,
) -> dict[str, Any]:
    # first AC per CF problem
    first: dict[str, dict[str, Any]] = {}
    for s in submissions:
        if s.get("verdict") != "OK":
            continue
        pid = cf_problem_id(s["problem"])
        if pid not in first or s["creationTimeSeconds"] < first[pid]["creationTimeSeconds"]:
            first[pid] = s

    def in_week(d: date, a: date = start, b: date = end) -> bool:
        return a <= d <= b

    prev_start, prev_end = start - timedelta(days=7), start - timedelta(days=1)
    week_cf = [s for s in first.values() if in_week(_d(s["creationTimeSeconds"]))]
    week_cses = [(p, at) for p, at in cses_solved if in_week(at.date())]
    prev_total = sum(1 for s in first.values() if in_week(_d(s["creationTimeSeconds"]), prev_start, prev_end)) + sum(
        1 for _, at in cses_solved if in_week(at.date(), prev_start, prev_end)
    )
    week_subs = [s for s in submissions if in_week(_d(s["creationTimeSeconds"])) and s.get("verdict") not in (None, "TESTING")]
    accepted = sum(1 for s in week_subs if s.get("verdict") == "OK")

    daily = Counter()
    for s in week_cf:
        daily[_d(s["creationTimeSeconds"])] += 1
    for _, at in week_cses:
        daily[at.date()] += 1

    tags = Counter()
    bands = {"below": 0, "at": 0, "above": 0}
    ratings: list[int] = []
    hardest: dict[str, Any] | None = None
    for s in week_cf:
        p = s["problem"]
        tags.update(t for t in p.get("tags", []) if not t.startswith("*"))
        r = p.get("rating")
        if r:
            ratings.append(r)
            bands["below" if r < rating - 100 else "above" if r > rating + 100 else "at"] += 1
            if hardest is None or r > (hardest["rating"] or 0):
                hardest = {"source": "codeforces", "id": cf_problem_id(p), "title": p.get("name", ""),
                           "url": cf_problem_url(p.get("contestId"), p.get("index", "")), "rating": r}
    for prob, _ in week_cses:
        tags.update(prob.tags)
        if prob.rating:
            bands["below" if prob.rating < rating - 100 else "above" if prob.rating > rating + 100 else "at"] += 1

    contests = [
        {"name": h["contestName"], "rank": h["rank"], "delta": h["newRating"] - h["oldRating"], "new_rating": h["newRating"]}
        for h in rating_history if in_week(_d(h["ratingUpdateTimeSeconds"]))
    ]

    # weakness changes: earliest snapshot in/before the week vs latest snapshot up to week end
    days = sorted(d for d in snapshots if d <= end)
    before = [d for d in days if d <= start] or days[:1]
    improved: list[dict[str, Any]] = []
    worsened: list[dict[str, Any]] = []
    if days and before and before[-1] != days[-1]:
        a, b = snapshots[before[-1]], snapshots[days[-1]]
        changes = [(t, a[t], b[t]) for t in b if t in a and abs(b[t] - a[t]) >= 0.01]
        improved = [{"tag": t, "before": x, "after": y} for t, x, y in sorted(changes, key=lambda c: c[2] - c[1]) if y < x][:5]
        worsened = [{"tag": t, "before": x, "after": y} for t, x, y in sorted(changes, key=lambda c: c[1] - c[2]) if y > x][:5]

    total = len(week_cf) + len(week_cses)
    highlights: list[str] = []
    if total == 0:
        highlights.append("No problems solved this week. Even 2–3 easy problems keep the habit going.")
    else:
        if prev_total:
            change = round(100 * (total - prev_total) / prev_total)
            highlights.append(f"{total} problems solved, {abs(change)}% {'more' if change >= 0 else 'fewer'} than the week before.")
        else:
            highlights.append(f"{total} problems solved this week.")
        if bands["above"]:
            highlights.append(f"{bands['above']} problem{'s' if bands['above'] != 1 else ''} above your rating: that's where growth happens.")
        elif ratings:
            highlights.append("Nothing above your rating yet. Add one stretch problem a day.")
        if tags:
            top, n = tags.most_common(1)[0]
            highlights.append(f"Most practised topic: {top} ({n}).")
    for c in contests:
        highlights.append(f"{c['name']}: rank {c['rank']}, rating {'+' if c['delta'] >= 0 else ''}{c['delta']}.")
    if improved:
        highlights.append(f"Biggest improvement: {improved[0]['tag']} (weakness {improved[0]['before']:.2f} → {improved[0]['after']:.2f}).")

    target_next = max(7, round(total * 1.15)) if total else 7
    return {
        "week_start": start,
        "week_end": end,
        "solved_cf": len(week_cf),
        "solved_cses": len(week_cses),
        "solved_total": total,
        "prev_total": prev_total,
        "submissions": len(week_subs),
        "accept_rate": round(accepted / len(week_subs), 3) if week_subs else None,
        "active_days": sum(1 for v in daily.values() if v),
        "daily": [{"day": start + timedelta(days=i), "count": daily.get(start + timedelta(days=i), 0)} for i in range(7)],
        "by_tag": [{"tag": t, "count": n} for t, n in tags.most_common(8)],
        "by_band": bands,
        "avg_rating": round(sum(ratings) / len(ratings)) if ratings else None,
        "hardest": hardest,
        "contests": contests,
        "rating_change": sum(c["delta"] for c in contests),
        "improved": improved,
        "worsened": worsened,
        "highlights": highlights,
        "next_focus": weak_tags[:3],
        "target_next_week": target_next,
    }
