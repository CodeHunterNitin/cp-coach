from __future__ import annotations

import math
from datetime import timedelta
from typing import Any

import pytest

from app.analysis import analyse, classify, tag_shares

from .conftest import NOW, cf, cses, sub

T0 = int(NOW.timestamp()) if False else int((NOW - timedelta(days=0)).replace().timestamp())


def _ts(days_ago: float) -> int:
    from datetime import timezone
    return int((NOW - timedelta(days=days_ago)).replace(tzinfo=timezone.utc).timestamp())


def problemset() -> list:
    # 10 problems rated 800..1400 (in range for r=1200 -> [800, 1400]); one 2000 problem out of range.
    return [
        cf("1A", 800, ["dp"]), cf("2A", 900, ["dp", "greedy"]), cf("3A", 1000, ["greedy"]),
        cf("4A", 1100, ["math"]), cf("5A", 1200, ["math", "greedy"]), cf("6A", 1300, ["graphs"]),
        cf("7A", 1400, ["dp"]), cf("8A", 1000, ["greedy", "*special"]), cf("9A", 900, ["greedy"]),
        cf("10A", 1100, ["implementation"]), cf("11A", 2000, ["dp"]),
    ]


def test_tag_shares() -> None:
    shares = tag_shares(problemset(), 1400)
    assert shares["dp"] == pytest.approx(3 / 10)
    assert shares["greedy"] == pytest.approx(5 / 10)
    assert "geometry" not in shares


def test_weakness_formula_matches_spec(cfg: dict[str, Any]) -> None:
    acfg = cfg["analysis"]
    subs = [
        sub(1, "A", ["dp"], 800, "WRONG_ANSWER", _ts(12)),
        sub(1, "A", ["dp"], 800, "OK", _ts(10)),
        sub(3, "A", ["greedy"], 1000, "OK", _ts(1)),
        sub(9, "A", ["greedy"], 900, "OK", _ts(2)),
        sub(5, "A", ["math", "greedy"], 1200, "OK", _ts(3)),
        sub(5, "A", ["math", "greedy"], 1200, "TIME_LIMIT_EXCEEDED", _ts(3)),
        sub(6, "A", ["graphs"], 1300, "TESTING", _ts(0)),  # pending: ignored
    ]
    res = analyse(subs, problemset(), [], 1200, acfg, NOW)
    by = res.by_tag()
    assert res.total_solved == 4
    dp = by["dp"]
    # s=1, q=1/4, p=3/10, f=1/2, R=800, Δ=10
    g = 1 - min(1, (1 / 4) / (3 / 10))
    h = (1200 - 800) / 1200
    d = 1 - math.exp(-10 / 30)
    w = 0.35 * g + 0.25 * 0.5 + 0.25 * h + 0.15 * d
    assert dp.solved == 1 and dp.fail_rate == pytest.approx(0.5)
    assert dp.g == pytest.approx(g, abs=1e-4)
    assert dp.h == pytest.approx(h, abs=1e-4)
    assert dp.d == pytest.approx(d, abs=1e-3)
    assert dp.weakness == pytest.approx(w, abs=1e-3)
    assert dp.expected_solved == pytest.approx(1.2)

    greedy = by["greedy"]  # s=3, q=0.75 >= p=0.5 -> g=0
    assert greedy.g == 0
    assert greedy.fail_rate == pytest.approx(1 / 4)

    graphs = by["graphs"]  # never solved, never judged: h=1, d=1, f=0, g=1
    assert graphs.weakness == pytest.approx(0.35 + 0.25 + 0.15)
    assert graphs.classification == "weak"
    assert graphs.days_since_last is None
    assert by["dp"].weakness >= by["greedy"].weakness
    assert res.tags[0].weakness == max(t.weakness for t in res.tags)  # sorted weakest first


def test_ignores_special_and_rare_tags(cfg: dict[str, Any]) -> None:
    acfg = dict(cfg["analysis"], min_tag_share=0.15)
    res = analyse([], problemset(), [], 1200, acfg, NOW)
    tags = {t.tag for t in res.tags}
    assert "*special" not in tags
    assert "implementation" not in tags and "graphs" not in tags  # 1/10 < 0.15
    assert {"dp", "greedy", "math"} <= tags


def test_unrated_uses_800(cfg: dict[str, Any]) -> None:
    res = analyse([], problemset(), [], None, cfg["analysis"], NOW)
    assert res.unrated and res.rating_used == 800
    # only the 800..1000 problems count toward p_t for r=800
    assert {t.tag for t in res.tags} == {"dp", "greedy"}


def test_cses_ticks_count_toward_solved_and_recency(cfg: dict[str, Any]) -> None:
    ticked = [(cses("1633", 1000, ["dp"], "Dynamic Programming", 5000), NOW - timedelta(days=1))]
    without = analyse([], problemset(), [], 1200, cfg["analysis"], NOW).by_tag()["dp"]
    with_ = analyse([], problemset(), ticked, 1200, cfg["analysis"], NOW).by_tag()["dp"]
    assert with_.solved == 1 and with_.solved_cses == 1 and with_.solved_cf == 0
    assert with_.days_since_last == pytest.approx(1.0)
    assert with_.avg_rating is None  # R_t is Codeforces-only
    assert with_.weakness < without.weakness


def test_classify_thresholds(cfg: dict[str, Any]) -> None:
    a = cfg["analysis"]
    assert classify(0.55, a) == "weak"
    assert classify(0.549, a) == "developing"
    assert classify(0.35, a) == "developing"
    assert classify(0.349, a) == "strong"
