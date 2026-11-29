from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

import httpx
import pytest

from app.sources.cses import (
    CsesLayoutError,
    CsesRefreshTooSoon,
    CsesStore,
    RawCsesProblem,
    estimate_ratings,
    parse_problemset,
    parse_user_stats,
    round_to_100,
    tags_for,
)

from .conftest import FIXTURES

HTML = (FIXTURES / "cses_problemset.html").read_text(encoding="utf-8")


def test_parses_saved_fixture() -> None:
    problems = parse_problemset(HTML)
    assert len(problems) == 400
    first = problems[0]
    assert (first.id, first.title, first.section, first.solvers, first.attempts) == (
        "1068", "Weird Algorithm", "Introductory Problems", 185014, 193121,
    )
    sections = {p.section for p in problems}
    assert "General" not in sections  # the General block has no tasks
    assert {"Dynamic Programming", "Graph Algorithms", "Additional Problems II"} <= sections
    assert len({p.id for p in problems}) == len(problems)
    assert all(p.solvers <= p.attempts for p in problems)


def test_layout_change_raises() -> None:
    with pytest.raises(CsesLayoutError):
        parse_problemset("<html><body><div class='content'><table></table></div></body></html>")


def test_round_to_100() -> None:
    assert round_to_100(849) == 800
    assert round_to_100(850) == 900
    assert round_to_100(2600) == 2600


def test_estimated_ratings_formula() -> None:
    probs = [RawCsesProblem(str(i), f"t{i}", "S", solvers, solvers + 1) for i, solvers in enumerate([1000, 500, 250, 100, 10])]
    r = estimate_ratings(probs)
    # percentile = fraction of others with fewer solvers; D = 1 - percentile
    assert r["0"] == 800        # most solvers: D = 0
    assert r["1"] == 1300       # D = 0.25 -> 1250 -> 1300
    assert r["2"] == 1700       # D = 0.5  -> 1700
    assert r["3"] == 2200       # D = 0.75 -> 2150 -> 2200
    assert r["4"] == 2600       # fewest: D = 1


def test_estimates_are_per_section_and_clipped() -> None:
    problems = parse_problemset(HTML)
    r = estimate_ratings(problems)
    assert all(800 <= v <= 2600 and v % 100 == 0 for v in r.values())
    dp = [p for p in problems if p.section == "Dynamic Programming"]
    most, fewest = max(dp, key=lambda p: p.solvers), min(dp, key=lambda p: p.solvers)
    assert r[most.id] == 800 and r[fewest.id] == 2600
    assert r["1068"] == 800  # Weird Algorithm


def test_tag_override_wins() -> None:
    tag_map = {"Dynamic Programming": ["dp"]}
    assert tags_for("1", "Dynamic Programming", tag_map, {}) == ["dp"]
    assert tags_for("1", "Dynamic Programming", tag_map, {"1": ["greedy"]}) == ["greedy"]
    assert tags_for("2", "Unknown Section", tag_map, {}) == []


def _store(tmp_path: Path, html: str) -> CsesStore:
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text=html))
    return CsesStore(data_dir=tmp_path, http=httpx.Client(transport=transport))


def test_store_refresh_saves_and_refuses_within_7_days(tmp_path: Path) -> None:
    store = _store(tmp_path, HTML)
    now = datetime(2026, 11, 1)
    data = store.refresh(now=now)
    saved = json.loads((tmp_path / "cses_problems.json").read_text())
    assert len(saved["problems"]) == 400 == len(data["problems"])
    p = saved["problems"][0]
    assert set(p) == {"id", "title", "url", "section", "solvers", "attempts", "estimated_rating"}
    assert p["url"] == "https://cses.fi/problemset/task/1068"
    with pytest.raises(CsesRefreshTooSoon):
        store.refresh(now=now + timedelta(days=6))
    store.refresh(now=now + timedelta(days=7, seconds=1))  # allowed again


def test_layout_change_keeps_last_saved_json(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    _store(tmp_path, HTML).refresh(now=datetime(2026, 1, 1))
    broken = _store(tmp_path, "<html><div class='content'>new layout</div></html>")
    data = broken.refresh(now=datetime(2026, 2, 1))
    assert len(data["problems"]) == 400
    assert "layout changed" in caplog.text
    assert json.loads((tmp_path / "cses_problems.json").read_text())["fetched_at"].startswith("2026-01-01")


def test_user_stats_requires_login() -> None:
    res = parse_user_stats((FIXTURES / "cses_user_stats_login_required.html").read_text())
    assert res.readable is False
    assert res.solved_ids == []
    assert "logged-in" in res.message


def test_user_stats_readable_page() -> None:
    html = (
        "<div class='content'><table>"
        "<tr><td><a href='/problemset/task/1068/' class='task-score icon full'></a></td>"
        "<td><a href='/problemset/task/1083/' class='task-score icon zero'></a></td></tr></table></div>"
    )
    res = parse_user_stats(html)
    assert res.readable and res.solved_ids == ["1068"]
