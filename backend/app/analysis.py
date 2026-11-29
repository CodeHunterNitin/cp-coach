"""Profile analysis: per-tag weakness scores from Codeforces submissions (+ ticked CSES problems).

Pure functions: no I/O, so they are easy to test.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable

from .schemas import Classification, TagStat
from .sources.base import Problem
from .sources.codeforces import cf_problem_id

PENDING_VERDICTS = {None, "TESTING"}


def clip01(x: float) -> float:
    return max(0.0, min(1.0, x))


@dataclass
class SolvedProblem:
    key: str
    tags: list[str]
    rating: int | None
    solved_at: datetime
    source: str


@dataclass
class AnalysisResult:
    rating_used: int
    unrated: bool
    total_solved: int
    tags: list[TagStat]
    solved: list[SolvedProblem] = field(default_factory=list)

    def by_tag(self) -> dict[str, TagStat]:
        return {t.tag: t for t in self.tags}

    def names(self, cls: Classification) -> list[str]:
        return [t.tag for t in self.tags if t.classification == cls]


def _ts(seconds: int) -> datetime:
    return datetime.fromtimestamp(seconds, tz=timezone.utc).replace(tzinfo=None)


def solved_cf_problems(submissions: Iterable[dict[str, Any]]) -> list[SolvedProblem]:
    """First AC per distinct Codeforces problem."""
    first: dict[str, SolvedProblem] = {}
    for s in submissions:
        if s.get("verdict") != "OK":
            continue
        p = s["problem"]
        key = "codeforces:" + cf_problem_id(p)
        t = _ts(s["creationTimeSeconds"])
        if key not in first or t < first[key].solved_at:
            first[key] = SolvedProblem(key, list(p.get("tags", [])), p.get("rating"), t, "codeforces")
    return list(first.values())


def tag_shares(problems: Iterable[Problem], max_rating: int, min_rating: int = 800) -> dict[str, float]:
    """p_t: share of Codeforces problems rated in [min_rating, max_rating] that carry tag t."""
    counts: dict[str, int] = defaultdict(int)
    total = 0
    for p in problems:
        if p.source != "codeforces" or p.rating is None or not (min_rating <= p.rating <= max_rating):
            continue
        total += 1
        for t in p.tags:
            counts[t] += 1
    if total == 0:
        return {}
    return {t: c / total for t, c in counts.items()}


def classify(w: float, cfg: dict[str, Any]) -> Classification:
    th = cfg["thresholds"]
    if w >= th["weak"]:
        return "weak"
    if w >= th["developing"]:
        return "developing"
    return "strong"


def analyse(
    submissions: list[dict[str, Any]],
    cf_problems: list[Problem],
    cses_solved: list[tuple[Problem, datetime]],
    rating: int | None,
    cfg: dict[str, Any],
    now: datetime | None = None,
) -> AnalysisResult:
    """Compute s_t, f_t, R_t, Δ_t, p_t, q_t and W_t for every relevant tag.

    cfg is the `analysis` section of config.yaml.
    """
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    unrated = rating is None or rating <= 0
    r = int(cfg["unrated_rating"]) if unrated else int(rating)  # type: ignore[arg-type]
    w = cfg["weights"]
    ignore = set(cfg["ignore_tags"])

    # submissions per tag (CF only)
    sub_total: dict[str, int] = defaultdict(int)
    sub_fail: dict[str, int] = defaultdict(int)
    for s in submissions:
        verdict = s.get("verdict")
        if verdict in PENDING_VERDICTS:
            continue
        for t in s["problem"].get("tags", []):
            sub_total[t] += 1
            if verdict != "OK":
                sub_fail[t] += 1

    cf_solved = solved_cf_problems(submissions)
    cses_list = [SolvedProblem(p.key, list(p.tags), p.rating, at, "cses") for p, at in cses_solved]
    all_solved = cf_solved + cses_list
    total_solved = len(all_solved)

    s_cf: dict[str, int] = defaultdict(int)
    s_cses: dict[str, int] = defaultdict(int)
    rating_sum: dict[str, float] = defaultdict(float)
    rating_n: dict[str, int] = defaultdict(int)
    last: dict[str, datetime] = {}
    for sp in all_solved:
        for t in sp.tags:
            if sp.source == "codeforces":
                s_cf[t] += 1
                if sp.rating is not None:
                    rating_sum[t] += sp.rating
                    rating_n[t] += 1
            else:
                s_cses[t] += 1
            if t not in last or sp.solved_at > last[t]:
                last[t] = sp.solved_at

    shares = tag_shares(cf_problems, r + 200)
    stats: list[TagStat] = []
    for tag, p_t in shares.items():
        if tag in ignore or p_t < cfg["min_tag_share"]:
            continue
        s_t = s_cf[tag] + s_cses[tag]
        q_t = s_t / total_solved if total_solved else 0.0
        f_t = clip01(sub_fail[tag] / sub_total[tag]) if sub_total[tag] else 0.0
        r_t = rating_sum[tag] / rating_n[tag] if rating_n[tag] else None
        delta = (now - last[tag]).total_seconds() / 86400 if tag in last else None

        g = clip01(1 - min(1.0, q_t / p_t))
        h = clip01(max(0.0, (r - r_t) / r)) if r_t is not None else 1.0
        d = clip01(1 - math.exp(-delta / cfg["recency_days"])) if delta is not None else 1.0
        wt = clip01(w["gap"] * g + w["fail"] * f_t + w["rating"] * h + w["recency"] * d)
        stats.append(
            TagStat(
                tag=tag,
                solved=s_t,
                solved_cf=s_cf[tag],
                solved_cses=s_cses[tag],
                submissions=sub_total[tag],
                fail_rate=round(f_t, 4),
                avg_rating=round(r_t, 1) if r_t is not None else None,
                days_since_last=round(delta, 1) if delta is not None else None,
                share_at_level=round(p_t, 4),
                my_share=round(q_t, 4),
                expected_solved=round(p_t * total_solved, 1),
                g=round(g, 4),
                f=round(f_t, 4),
                h=round(h, 4),
                d=round(d, 4),
                weakness=round(wt, 4),
                strength=round(1 - wt, 4),
                classification=classify(wt, cfg),
            )
        )
    stats.sort(key=lambda t: -t.weakness)
    return AnalysisResult(r, unrated, total_solved, stats, all_solved)
