"""Recommendations: daily set of 5, topic paths (Learn on CSES -> Apply on Codeforces), upsolve queue.

Principle: CSES teaches the standard technique, Codeforces practises it in contest-style problems.
Pure functions over already-loaded data.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Iterable, Literal

from .analysis import AnalysisResult
from .resources import resource_for
from .schemas import Recommendation, TagStat, TopicPath, UpsolveItem
from .sources.base import Problem
from .sources.codeforces import cf_problem_id, cf_problem_url

SlotKind = Literal["cses", "cf", "stretch"]

TAG_LABELS = {
    "dp": "Dynamic programming",
    "dfs and similar": "DFS and similar",
    "dsu": "DSU",
    "fft": "FFT",
    "2-sat": "2-SAT",
    "*special": "Special",
}


def label(tag: str) -> str:
    return TAG_LABELS.get(tag, tag[:1].upper() + tag[1:])


@dataclass
class RecContext:
    handle: str
    r: int
    analysis: AnalysisResult
    cf: list[Problem]
    cses: list[Problem]
    cfg: dict[str, Any]          # `recommender` section of config.yaml
    now: datetime
    beginner: bool = False
    exclude: frozenset[str] = frozenset()  # problem keys not allowed in the daily set
    attempted: frozenset[str] = frozenset()  # CF keys tried but never accepted (they live in the upsolve queue)

    @property
    def stats(self) -> dict[str, TagStat]:
        return self.analysis.by_tag()

    def band(self, which: str) -> tuple[int, int]:
        lo, hi = self.cfg[which]
        return self.r + lo, self.r + hi


# ---------------------------------------------------------------------- scoring
def score(p: Problem, ctx: RecContext) -> float:
    stats = ctx.stats
    weights = [stats[t].weakness for t in p.tags if t in stats]
    s = max(weights) if weights else 0.0
    zlo, zhi = ctx.cfg["stretch_zone"]
    if p.rating is not None and ctx.r + zlo <= p.rating <= ctx.r + zhi:
        s += ctx.cfg["stretch_bonus"]
    if p.source == "codeforces" and len(p.tags) > ctx.cfg["many_tags_threshold"]:
        s -= ctx.cfg["many_tags_penalty"]
    s += ctx.cfg.get("quality_weight", 0.0) * quality(p)
    return round(s, 4)


def quality(p: Problem) -> float:
    """0..1 proxy for a well-known, well-tested problem: log10 of solver count, 100 -> 0, 100k -> 1."""
    if not p.solvers or p.solvers <= 0:
        return 0.0
    return max(0.0, min(1.0, (math.log10(p.solvers) - 2) / 3))


def is_practice_candidate(p: Problem, ctx: RecContext) -> bool:
    """Excludes April-Fools style (*special) problems and problems already sitting in the upsolve queue."""
    return "*special" not in p.tags and p.key not in ctx.attempted


def ordered_focus_tags(ctx: RecContext, cls: str = "weak") -> list[str]:
    """Tags of the given class, weakest first. Falls back to all tags by weakness."""
    tags = [t for t in ctx.analysis.tags if t.classification == cls]
    if not tags:
        tags = list(ctx.analysis.tags)
    return [t.tag for t in sorted(tags, key=lambda t: -t.weakness)]


def is_recent(p: Problem, ctx: RecContext) -> bool:
    if p.contest_start is None:
        return False
    cutoff = ctx.now - timedelta(days=365 * ctx.cfg["recent_contest_years"])
    return datetime.fromtimestamp(p.contest_start, tz=timezone.utc).replace(tzinfo=None) >= cutoff


# ---------------------------------------------------------------------- reasons
def tag_reason(tag: str, ctx: RecContext) -> str:
    st = ctx.stats.get(tag)
    if st is None:
        return f"{label(tag)}"
    parts = [f"you solved {st.solved}", f"typical for your level is {max(1, round(st.expected_solved))}"]
    tail = (
        f"and {round(st.fail_rate * 100)}% of your submissions failed"
        if st.submissions
        else "and you haven't submitted any yet"
    )
    text = f"{label(tag)}: {', '.join(parts)}, {tail}"
    if st.days_since_last is not None and st.days_since_last > 60:
        text += f" (last solve {int(st.days_since_last)} days ago)"
    return text + "."


def _rec(p: Problem, kind: str, ctx: RecContext, tag: str | None, reason: str) -> Recommendation:
    res_name, res_url = resource_for(tag) if tag else (None, None)
    return Recommendation(
        problem=p, kind=kind, score=score(p, ctx), reason=reason, tag=tag, resource_name=res_name, resource_url=res_url
    )


def _solved_by(p: Problem) -> str:
    return f", solved by {p.solvers:,}" if p.solvers else ""


def _rating_str(p: Problem) -> str:
    if p.rating is None:
        return "unrated"
    return f"est. {p.rating}" if p.rating_is_estimate else str(p.rating)


# ---------------------------------------------------------------------- candidate pools
def _in(p: Problem, lo: int, hi: int) -> bool:
    return p.rating is not None and lo <= p.rating <= hi


def cses_candidates(ctx: RecContext, tag: str, used: set[str], relax: bool = False) -> list[Problem]:
    """Unsolved CSES problems with `tag`, inside the CSES band, easiest (most solvers) first.

    With relax=True (used only when no weak tag has anything in band, e.g. for very high ratings),
    the band's lower edge is lowered in 300 steps.
    """
    pool = [p for p in ctx.cses if tag in p.tags and not p.solved_by_me and p.key not in used and p.key not in ctx.exclude]
    lo, hi = ctx.band("cses_band")
    for _ in range(8 if relax else 1):
        picked = [p for p in pool if _in(p, lo, hi)]
        if picked:
            return sorted(picked, key=lambda p: -(p.solvers or 0))
        lo -= 300
    return []


def cf_candidates(ctx: RecContext, tags: Iterable[str], lo: int, hi: int, used: set[str]) -> list[Problem]:
    """Unsolved CF problems touching `tags`, in [lo, hi], best score first, recent contests preferred."""
    tagset = set(tags)
    pool = [
        p
        for p in ctx.cf
        if not p.solved_by_me
        and p.key not in used
        and p.key not in ctx.exclude
        and _in(p, lo, hi)
        and tagset.intersection(p.tags)
        and is_practice_candidate(p, ctx)
    ]
    recent = [p for p in pool if is_recent(p, ctx)]
    if len(recent) >= 3:
        pool = recent
    rng = random.Random(f"{ctx.handle}:{ctx.now.date().isoformat()}")
    rng.shuffle(pool)  # vary day to day among equal scores, deterministic within a day
    return sorted(pool, key=lambda p: -score(p, ctx))


def _widen(fn: Callable[[int, int], list[Problem]], lo: int, hi: int) -> list[Problem]:
    """Try [lo, hi]; if empty, lower the bottom edge in 200 steps (e.g. ratings above the problemset ceiling)."""
    for _ in range(12):
        got = fn(lo, hi)
        if got or lo <= 800:
            return got
        lo = max(800, lo - 200)
    return []


# ---------------------------------------------------------------------- daily set
SLOTS: list[SlotKind] = ["cses", "cses", "cf", "cf", "stretch"]


def pick_for_slot(kind: SlotKind, ctx: RecContext, used: set[str], slot_index: int) -> Recommendation | None:
    if ctx.beginner:
        return _pick_beginner(kind, ctx, used, slot_index)
    weak = ordered_focus_tags(ctx, "weak")
    if kind == "cses":
        # rotate the starting tag so the two CSES slots come from different weak tags when possible
        start = sum(1 for k in SLOTS[:slot_index] if k == "cses")
        order = weak[start:] + weak[:start]
        for relax in (False, True):
            for tag in order:
                cands = cses_candidates(ctx, tag, used, relax)
                if cands:
                    p = cands[0]
                    return _rec(p, "cses", ctx, tag, f"{tag_reason(tag, ctx)} Start with CSES '{p.title}' ({_rating_str(p)}).")
        return None
    if kind == "cf":
        start = sum(1 for k in SLOTS[:slot_index] if k == "cf")
        order = (weak[start:] + weak[:start])[:6]
        lo, hi = ctx.band("cf_band")
        for relax in (False, True):
            for tag in order:
                if relax:
                    cands = _widen(lambda a, b: cf_candidates(ctx, [tag], a, b, used), lo, hi)
                else:
                    cands = cf_candidates(ctx, [tag], lo, hi, used)
                if cands:
                    p = cands[0]
                    return _rec(p, "cf", ctx, tag, f"{tag_reason(tag, ctx)} Practise it contest-style with '{p.title}' ({_rating_str(p)}{_solved_by(p)}).")
        return None
    # stretch
    lo, hi = ctx.r + ctx.cfg["stretch_problem_band"][0], ctx.r + ctx.cfg["stretch_problem_band"][1]
    for relax, cls in [(r, c) for r in (False, True) for c in ("developing", "weak", "strong")]:
        tags = [t.tag for t in ctx.analysis.tags if t.classification == cls]
        if not tags:
            continue
        if relax:
            cands = _widen(lambda a, b: cf_candidates(ctx, tags, a, b, used), lo, hi)
        else:
            cands = cf_candidates(ctx, tags, lo, hi, used)
        if cands:
            p = cands[0]
            stats = ctx.stats
            tag = max((t for t in p.tags if t in stats and stats[t].classification == cls), key=lambda t: stats[t].weakness, default=None)
            diff = (p.rating or ctx.r) - ctx.r
            reason = f"Stretch: {label(tag) if tag else 'this topic'} is {cls} for you; '{p.title}' is {p.rating} ({diff:+d} vs your rating)."
            return _rec(p, "stretch", ctx, tag, reason)
    return None


def _pick_beginner(kind: SlotKind, ctx: RecContext, used: set[str], slot_index: int = 0) -> Recommendation | None:
    """0 submissions: CSES Introductory + Sorting and Searching, then CF 800-1000."""
    if kind == "cses":
        sections = list(ctx.cfg["beginner_cses_sections"])
        start = sum(1 for k in SLOTS[:slot_index] if k == "cses") % max(1, len(sections))
        for section in sections[start:] + sections[:start]:
            pool = [p for p in ctx.cses if p.section == section and not p.solved_by_me and p.key not in used and p.key not in ctx.exclude]
            if pool:
                p = max(pool, key=lambda q: q.solvers or 0)
                return _rec(p, "cses", ctx, p.tags[0] if p.tags else None,
                            f"New to Codeforces: CSES {section} teaches the basics. Start with '{p.title}' ({_rating_str(p)}).")
        return None
    lo, hi = ctx.cfg["beginner_cf_band"]
    if kind == "stretch":
        lo = hi  # the 5th problem is the top of the beginner band
    pool = [p for p in ctx.cf if not p.solved_by_me and p.key not in used and p.key not in ctx.exclude and _in(p, lo, hi) and is_practice_candidate(p, ctx)]
    recent = [p for p in pool if is_recent(p, ctx)]
    pool = recent or pool
    pool.sort(key=lambda p: (p.rating or 0, -(p.solvers or 0)))
    if not pool:
        return None
    p = pool[0]
    tag = p.tags[0] if p.tags else None
    return _rec(p, "stretch" if kind == "stretch" else "cf", ctx, tag,
                f"No Codeforces submissions yet: '{p.title}' ({p.rating}) is a well-solved warm-up in the 800-1000 range.")


def build_daily(ctx: RecContext, kept: list[Recommendation | None] | None = None) -> list[Recommendation]:
    """Fill the 5 slots. `kept[i]` (if given and not None) stays in slot i; empty slots get new picks."""
    kept = kept or [None] * len(SLOTS)
    used = {r.problem.key for r in kept if r is not None}
    out: list[Recommendation] = []
    for i, kind in enumerate(SLOTS):
        rec = kept[i] if i < len(kept) else None
        if rec is None:
            rec = pick_for_slot(kind, ctx, used, i)
        if rec is not None:
            used.add(rec.problem.key)
            out.append(rec)
    return out


# ---------------------------------------------------------------------- topic path
def topic_path(tag: str, ctx: RecContext) -> TopicPath:
    cfg = ctx.cfg
    st = ctx.stats.get(tag)
    lo_c = ctx.r + cfg["cses_band"][0]
    pool = [p for p in ctx.cses if tag in p.tags]
    above = sorted([p for p in pool if (p.rating or 0) >= lo_c], key=lambda p: -(p.solvers or 0))
    below = sorted([p for p in pool if (p.rating or 0) < lo_c], key=lambda p: -(p.rating or 0))
    learn_problems = (above + below)[: cfg["learn_max"]]
    learn = [
        _rec(p, "learn", ctx, tag, f"Classic {p.section} problem ({_rating_str(p)}, solved by {p.solvers:,} users).")
        for p in learn_problems
    ]
    learn_solved = sum(1 for p in learn_problems if p.solved_by_me)
    need = min(cfg["unlock_after_learn_solved"], len(learn_problems))
    unlocked = learn_solved >= need

    lo, hi = ctx.band("cf_band")

    def _apply(a: int, b: int) -> list[Problem]:
        cands = [p for p in ctx.cf if tag in p.tags and not p.solved_by_me and _in(p, a, b) and is_practice_candidate(p, ctx)]
        recent = [p for p in cands if is_recent(p, ctx)]
        if len(recent) >= cfg["apply_count"]:
            cands = recent
        return sorted(cands, key=lambda p: (p.rating or 0, -(p.solvers or 0)))

    apply_problems = _widen(_apply, lo, hi)[: cfg["apply_count"]]
    apply = [_rec(p, "apply", ctx, tag, f"Contest-style {label(tag).lower()} at {p.rating}.") for p in apply_problems]
    res_name, res_url = resource_for(tag)
    return TopicPath(
        tag=tag,
        weakness=st.weakness if st else 0.0,
        classification=st.classification if st else "developing",
        resource_name=res_name,
        resource_url=res_url,
        learn=learn,
        learn_solved=learn_solved,
        apply_unlocked=unlocked,
        apply=apply,
    )


def topic_paths(ctx: RecContext, fallback: int = 3) -> list[TopicPath]:
    """One path per weak tag; if nothing is weak, the `fallback` weakest developing tags."""
    weak = [t.tag for t in ctx.analysis.tags if t.classification == "weak"]
    if not weak:
        weak = [t.tag for t in ctx.analysis.tags if t.classification == "developing"][:fallback]
    weak.sort(key=lambda t: -ctx.stats[t].weakness)
    return [topic_path(t, ctx) for t in weak]


# ---------------------------------------------------------------------- upsolve
def upsolve_queue(
    submissions: list[dict[str, Any]],
    cf_by_id: dict[str, Problem],
    contest_names: dict[int, str] | None = None,
) -> list[UpsolveItem]:
    """CF problems attempted during a contest (participantType CONTESTANT) but never accepted."""
    names = contest_names or {}
    accepted = {cf_problem_id(s["problem"]) for s in submissions if s.get("verdict") == "OK"}
    agg: dict[str, dict[str, Any]] = {}
    for s in submissions:
        if s.get("author", {}).get("participantType") != "CONTESTANT":
            continue
        pid = cf_problem_id(s["problem"])
        if pid in accepted:
            continue
        a = agg.setdefault(pid, {"last": 0, "n": 0, "raw": s["problem"]})
        a["n"] += 1
        a["last"] = max(a["last"], s["creationTimeSeconds"])
    items: list[UpsolveItem] = []
    for pid, a in agg.items():
        raw = a["raw"]
        p = cf_by_id.get(pid) or Problem(
            source="codeforces",
            id=pid,
            title=raw.get("name", pid),
            url=cf_problem_url(raw.get("contestId"), raw.get("index", "")),
            rating=raw.get("rating"),
            tags=list(raw.get("tags", [])),
            contest_id=raw.get("contestId"),
        )
        items.append(UpsolveItem(problem=p, contest_name=names.get(raw.get("contestId", -1)), last_attempt=a["last"], attempts=a["n"]))
    items.sort(key=lambda i: -i.last_attempt)
    return items


# ---------------------------------------------------------------------- ladders
def ladder(
    cf: list[Problem], rating: int, per_rung: int, tag: str | None = None
) -> tuple[list[Problem], dict[int, tuple[int, int]]]:
    """A Codeforces ladder: for each rating rung, the `per_rung` most-solved problems (optionally one tag).

    Returns (problems of the selected rung, {rung: (solved, total)} for every rung).
    """
    by_rung: dict[int, list[Problem]] = {}
    for p in cf:
        if p.rating is None or "*special" in p.tags or (tag and tag not in p.tags):
            continue
        by_rung.setdefault(p.rating, []).append(p)
    summary: dict[int, tuple[int, int]] = {}
    chosen: list[Problem] = []
    for rung, items in sorted(by_rung.items()):
        top = sorted(items, key=lambda p: -(p.solvers or 0))[:per_rung]
        summary[rung] = (sum(p.solved_by_me for p in top), len(top))
        if rung == rating:
            chosen = top
    return chosen, summary
