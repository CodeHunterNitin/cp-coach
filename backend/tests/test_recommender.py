from __future__ import annotations

from datetime import timedelta, timezone
from typing import Any

import pytest

from app import recommender as rec
from app.analysis import analyse

from .conftest import NOW, cf, cses, sub

RECENT = int((NOW - timedelta(days=100)).replace(tzinfo=timezone.utc).timestamp())
OLD = int((NOW - timedelta(days=365 * 6)).replace(tzinfo=timezone.utc).timestamp())


def world() -> tuple[list, list]:
    cfp = [
        # dp: weak tag (never solved)
        cf("100A", 1200, ["dp"], start=RECENT), cf("101A", 1300, ["dp"], start=RECENT),
        cf("102A", 1400, ["dp"], start=RECENT), cf("103A", 1500, ["dp"], start=RECENT),
        cf("104A", 1300, ["dp", "greedy", "math", "sortings"], start=RECENT),  # >3 tags
        cf("105A", 1200, ["dp"], start=OLD),
        cf("106A", 1700, ["dp"], start=RECENT),  # out of band (r+300 = 1600)
        # graphs: weak too
        cf("110A", 1250, ["graphs"], start=RECENT), cf("111A", 1350, ["graphs"], start=RECENT),
        cf("112A", 1150, ["graphs"], start=RECENT),
        # greedy: solved a lot -> developing/strong
        cf("120A", 1000, ["greedy"], solved=True), cf("121A", 1100, ["greedy"], solved=True),
        cf("122A", 1200, ["greedy"], solved=True), cf("123A", 1250, ["greedy"], solved=True),
        cf("124A", 1500, ["greedy"], start=RECENT), cf("125A", 1550, ["greedy"], start=RECENT),
    ]
    cs = [
        cses("1633", 1000, ["dp"], "Dynamic Programming", 90000),
        cses("1634", 1100, ["dp"], "Dynamic Programming", 80000),
        cses("1635", 1200, ["dp"], "Dynamic Programming", 70000),
        cses("1636", 1300, ["dp"], "Dynamic Programming", 60000),
        cses("1637", 1600, ["dp"], "Dynamic Programming", 50000),
        cses("1638", 2400, ["dp"], "Dynamic Programming", 100),  # outside CSES band
        cses("1192", 900, ["graphs"], "Graph Algorithms", 70000),
        cses("1666", 1000, ["graphs"], "Graph Algorithms", 60000),
        cses("1068", 800, ["implementation"], "Introductory Problems", 185000),
        cses("1083", 900, ["implementation"], "Introductory Problems", 160000),
        cses("1621", 900, ["sortings"], "Sorting and Searching", 120000),
    ]
    return cfp, cs


def subs_for_greedy() -> list[dict[str, Any]]:
    t = int((NOW - timedelta(days=2)).replace(tzinfo=timezone.utc).timestamp())
    return [sub(120 + i, "A", ["greedy"], r, "OK", t) for i, r in enumerate([1000, 1100, 1200, 1250])]


def ctx_for(cfg: dict[str, Any], r: int = 1300, beginner: bool = False, subs: list | None = None) -> rec.RecContext:
    cfp, cs = world()
    subs = subs_for_greedy() if subs is None else subs
    res = analyse(subs, cfp, [], r, cfg["analysis"], NOW)
    return rec.RecContext(handle="me", r=r, analysis=res, cf=cfp, cses=cs, cfg=cfg["recommender"], now=NOW, beginner=beginner)


def test_score_bonus_and_penalty(cfg: dict[str, Any]) -> None:
    ctx = ctx_for(cfg)
    w_dp = ctx.stats["dp"].weakness
    qw = cfg["recommender"]["quality_weight"]
    by = {p.id: p for p in ctx.cf}
    q = rec.quality(by["100A"])  # every test problem has 1000 solvers
    assert q == pytest.approx(1 / 3)
    assert rec.score(by["100A"], ctx) == round(w_dp + qw * q, 4)                 # 1200: no bonus
    assert rec.score(by["102A"], ctx) == round(w_dp + 0.1 + qw * q, 4)           # 1400 in [r+100, r+200]
    top = max(ctx.stats[t].weakness for t in by["104A"].tags if t in ctx.stats)
    assert rec.score(by["104A"], ctx) == round(top - 0.2 + qw * q, 4)


def test_quality_scale() -> None:
    assert rec.quality(cf("1A", 800, [], solvers=100)) == 0
    assert rec.quality(cf("1A", 800, [], solvers=100000)) == 1
    assert rec.quality(cf("1A", 800, [], solvers=0)) == 0


def test_skips_special_and_upsolve_problems(cfg: dict[str, Any]) -> None:
    ctx = ctx_for(cfg)
    ctx.cf.append(cf("130A", 1300, ["dp", "*special"], start=RECENT, solvers=99999))
    ctx.attempted = frozenset({"codeforces:100A", "codeforces:101A"})
    picked = {r.problem.id for r in rec.build_daily(ctx)}
    assert not picked & {"130A", "100A", "101A"}


def test_ladder_rungs() -> None:
    probs = [cf(f"{i}A", 1200, ["dp"] if i % 2 else ["math"], solved=i < 3, solvers=i * 10) for i in range(1, 11)]
    probs += [cf("50A", 1300, ["dp"]), cf("51A", 1300, ["dp", "*special"])]
    chosen, summary = rec.ladder(probs, 1200, per_rung=4)
    assert [p.id for p in chosen] == ["10A", "9A", "8A", "7A"]  # most solved first
    assert summary[1200] == (0, 4) and summary[1300] == (0, 1)
    chosen, summary = rec.ladder(probs, 1200, per_rung=10, tag="dp")
    assert all("dp" in p.tags for p in chosen) and summary[1200] == (1, 5)


def test_daily_set_shape_and_bands(cfg: dict[str, Any]) -> None:
    ctx = ctx_for(cfg)
    daily = rec.build_daily(ctx)
    kinds = [r.kind for r in daily]
    assert kinds == ["cses", "cses", "cf", "cf", "stretch"]
    keys = [r.problem.key for r in daily]
    assert len(set(keys)) == 5
    for r in daily:
        assert not r.problem.solved_by_me
        assert r.reason
        if r.kind == "cses":
            assert r.problem.source == "cses" and 1000 <= r.problem.rating <= 1600
        elif r.kind == "cf":
            assert r.problem.source == "codeforces" and 1200 <= r.problem.rating <= 1600
        else:
            assert r.problem.source == "codeforces" and 1500 <= r.problem.rating <= 1600
    # the two CSES problems come from different weak tags, easiest (most solvers) first
    cses_recs = [r for r in daily if r.kind == "cses"]
    assert len({r.tag for r in cses_recs}) == 2
    assert all(ctx.stats[r.tag].classification == "weak" for r in cses_recs)
    for r in cses_recs:  # easiest (most solvers) in-band problem of that tag
        best = max((p for p in ctx.cses if r.tag in p.tags and 1000 <= p.rating <= 1600), key=lambda p: p.solvers)
        assert r.problem.id == best.id
        assert f"Start with CSES '{best.title}'" in r.reason
    dp = rec.cses_candidates(ctx, "dp", set())
    assert dp[0].id == "1633" and all(1000 <= p.rating <= 1600 for p in dp)
    dp_pick = next((r for r in cses_recs if r.tag == "dp"), cses_recs[0])
    assert dp_pick.resource_url and "usaco.guide" in dp_pick.resource_url


def test_prefers_recent_contests_and_excludes(cfg: dict[str, Any]) -> None:
    ctx = ctx_for(cfg)
    first = rec.build_daily(ctx)
    assert all(r.problem.id != "105A" for r in first)  # old contest not chosen when recent exist
    ctx.exclude = frozenset(r.problem.key for r in first)
    second = rec.build_daily(ctx)
    assert not {r.problem.key for r in second} & ctx.exclude


def test_kept_slots_are_preserved(cfg: dict[str, Any]) -> None:
    ctx = ctx_for(cfg)
    first = rec.build_daily(ctx)
    kept = list(first)
    kept[2] = None  # e.g. the user skipped slot 2
    ctx.exclude = frozenset({first[2].problem.key})
    again = rec.build_daily(ctx, kept)
    assert [r.problem.key for i, r in enumerate(again) if i != 2] == [r.problem.key for i, r in enumerate(first) if i != 2]
    assert again[2].problem.key != first[2].problem.key and again[2].kind == "cf"


def test_beginner_mode(cfg: dict[str, Any]) -> None:
    ctx = ctx_for(cfg, r=800, beginner=True, subs=[])
    daily = rec.build_daily(ctx)
    assert [r.problem.section for r in daily[:2]] == ["Introductory Problems", "Sorting and Searching"]
    assert daily[0].problem.id == "1068"
    # no CF problems at 800-1000 in this tiny world except solved greedy ones -> slots may be empty
    for r in daily[2:]:
        assert 800 <= r.problem.rating <= 1000


def test_topic_path_learn_then_apply(cfg: dict[str, Any]) -> None:
    ctx = ctx_for(cfg)
    path = rec.topic_path("dp", ctx)
    assert 3 <= len(path.learn) <= 5
    assert [r.problem.id for r in path.learn][:3] == ["1633", "1634", "1635"]  # classics: most solvers first
    assert not path.apply_unlocked
    ratings = [r.problem.rating for r in path.apply]
    assert ratings == sorted(ratings) and all(1200 <= x <= 1600 for x in ratings)
    # solve 3 learn problems -> apply unlocks
    ctx.cses = [p.model_copy(update={"solved_by_me": p.id in {"1633", "1634", "1635"}}) for p in ctx.cses]
    assert rec.topic_path("dp", ctx).apply_unlocked


def test_upsolve_queue() -> None:
    subs = [
        sub(200, "A", ["dp"], 1500, "WRONG_ANSWER", 1000, "CONTESTANT"),
        sub(200, "A", ["dp"], 1500, "WRONG_ANSWER", 1100, "CONTESTANT"),
        sub(201, "B", ["math"], 1600, "TIME_LIMIT_EXCEEDED", 3000, "CONTESTANT"),
        sub(202, "C", ["math"], 1600, "WRONG_ANSWER", 2000, "CONTESTANT"),
        sub(202, "C", ["math"], 1600, "OK", 2500, "PRACTICE"),          # accepted later -> not in queue
        sub(203, "D", ["math"], 1600, "WRONG_ANSWER", 4000, "PRACTICE"),  # not a contest attempt
    ]
    q = rec.upsolve_queue(subs, {}, {200: "Round 200"})
    assert [i.problem.id for i in q] == ["201B", "200A"]
    assert q[1].attempts == 2 and q[1].contest_name == "Round 200"
