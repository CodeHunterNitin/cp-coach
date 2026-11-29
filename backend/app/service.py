"""Glue between the HTTP layer, the data sources, analysis and recommender."""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import recommender as rec
from .analysis import AnalysisResult, analyse
from .config import get_config
from .db import DailySet, Skip, TagSnapshot
from .schemas import (
    AnalysisResponse,
    ContestPoint,
    DayCount,
    LadderResponse,
    LadderRung,
    CsesListResponse,
    CsesSection,
    Meta,
    ProfileResponse,
    ProgressResponse,
    RatingBucket,
    Recommendation,
    RecommendationsResponse,
    SnapshotPoint,
    TopicResponse,
    WeekBucket,
)
from .sources.base import Problem
from .sources.codeforces import CodeforcesClient, CodeforcesError, CodeforcesSource, solved_ids_from_submissions
from .sources.cses import CsesSource, CsesStore


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


@dataclass
class UserData:
    handle: str
    info: dict[str, Any]
    rating_history: list[dict[str, Any]]
    submissions: list[dict[str, Any]]
    stale: bool
    fetched_at: datetime

    @property
    def rating(self) -> int | None:
        return self.info.get("rating")


class Coach:
    def __init__(self, db: Session, client: CodeforcesClient | None = None, store: CsesStore | None = None) -> None:
        self.db = db
        self.cfg = get_config()
        self.client = client or CodeforcesClient(db)
        self.cf_source = CodeforcesSource(self.client)
        self.cses_source = CsesSource(db, store)

    # ------------------------------------------------------------------ loading
    def user(self, handle: str, force: bool = False) -> UserData:
        info = self.client.user_info(handle, force)
        hist = self.client.user_rating(handle, force)
        subs = self.client.user_status(handle, force)
        return UserData(
            handle=info.data[0]["handle"],
            info=info.data[0],
            rating_history=hist.data,
            submissions=subs.data,
            stale=info.stale or hist.stale or subs.stale,
            fetched_at=min(info.fetched_at, hist.fetched_at, subs.fetched_at),
        )

    def _meta(self, user: UserData | None) -> Meta:
        stale = (user.stale if user else False) or self.cf_source.stale
        return Meta(
            stale=stale,
            stale_message=(
                f"Codeforces is unreachable right now, so this uses cached data from {user.fetched_at:%Y-%m-%d %H:%M} UTC."
                if stale and user
                else ("Codeforces is unreachable right now, so this uses cached data." if stale else None)
            ),
            fetched_at=user.fetched_at if user else None,
        )

    def cf_problems(self, submissions: list[dict[str, Any]]) -> list[Problem]:
        solved = solved_ids_from_submissions(submissions)
        return [p.model_copy(update={"solved_by_me": True}) if p.id in solved else p for p in self.cf_source.problems()]

    def cses_problems(self, handle: str) -> list[Problem]:
        return self.cses_source.problems_for(handle)

    def cses_solved_with_time(self, handle: str, cses: list[Problem]) -> list[tuple[Problem, datetime]]:
        by_id = {p.id: p for p in cses}
        return [(by_id[r.problem_id], r.solved_at) for r in self.cses_source.solved_rows(handle) if r.problem_id in by_id]

    def contest_names(self) -> dict[int, str]:
        try:
            return {c["id"]: c["name"] for c in self.client.contests().data}
        except CodeforcesError:
            return {}

    # ------------------------------------------------------------------ analysis
    def _analyse(self, user: UserData, cf: list[Problem], cses: list[Problem]) -> AnalysisResult:
        result = analyse(
            user.submissions,
            cf,
            self.cses_solved_with_time(user.handle, cses),
            user.rating,
            self.cfg["analysis"],
            utcnow(),
        )
        self._snapshot(user.handle, result)
        return result

    def _snapshot(self, handle: str, result: AnalysisResult) -> None:
        key, today = handle.lower(), utcnow().date()
        self.db.execute(delete(TagSnapshot).where(TagSnapshot.handle == key, TagSnapshot.day == today))
        for t in result.tags:
            self.db.add(TagSnapshot(handle=key, day=today, tag=t.tag, weakness=t.weakness, solved=t.solved))
        self.db.commit()

    def profile(self, handle: str) -> ProfileResponse:
        user = self.user(handle)
        cf_solved = {}
        for s in user.submissions:
            if s.get("verdict") == "OK":
                p = s["problem"]
                cf_solved[f"{p.get('contestId')}{p.get('index')}"] = p.get("rating")
        buckets: dict[int, int] = defaultdict(int)
        for r in cf_solved.values():
            if r:
                buckets[r] += 1
        return ProfileResponse(
            meta=self._meta(user),
            handle=user.handle,
            rating=user.info.get("rating"),
            max_rating=user.info.get("maxRating"),
            rank=user.info.get("rank"),
            max_rank=user.info.get("maxRank"),
            avatar=user.info.get("titlePhoto"),
            contests=[
                ContestPoint(
                    contest_id=c["contestId"], contest_name=c["contestName"], rank=c["rank"],
                    old_rating=c["oldRating"], new_rating=c["newRating"], time=c["ratingUpdateTimeSeconds"],
                )
                for c in user.rating_history
            ],
            total_submissions=len(user.submissions),
            total_solved_cf=len(cf_solved),
            total_solved_cses=len(self.cses_source.solved_ids(user.handle)),
            solved_by_rating=[RatingBucket(rating=k, count=v) for k, v in sorted(buckets.items())],
        )

    def analysis(self, handle: str) -> AnalysisResponse:
        user = self.user(handle)
        cf, cses = self.cf_problems(user.submissions), self.cses_problems(user.handle)
        res = self._analyse(user, cf, cses)
        return AnalysisResponse(
            meta=self._meta(user), handle=user.handle, rating_used=res.rating_used, unrated=res.unrated,
            total_solved=res.total_solved, tags=res.tags,
            weak=res.names("weak"), developing=res.names("developing"), strong=res.names("strong"),
        )

    # ------------------------------------------------------------------ recommendations
    def _context(self, user: UserData) -> tuple[rec.RecContext, list[Problem]]:
        cf, cses = self.cf_problems(user.submissions), self.cses_problems(user.handle)
        res = self._analyse(user, cf, cses)
        ctx = rec.RecContext(
            handle=user.handle.lower(), r=res.rating_used, analysis=res, cf=cf, cses=cses,
            cfg=self.cfg["recommender"], now=utcnow(), beginner=len(user.submissions) == 0,
            attempted=frozenset(self._attempted_keys(user.submissions)),
        )
        return ctx, cf

    @staticmethod
    def _attempted_keys(submissions: list[dict[str, Any]]) -> set[str]:
        solved = solved_ids_from_submissions(submissions)
        tried = {f"{s['problem'].get('contestId', '')}{s['problem'].get('index', '')}" for s in submissions}
        return {f"codeforces:{pid}" for pid in tried - solved}

    def ladder(self, handle: str, rating: int | None, tag: str | None) -> LadderResponse:
        user = self.user(handle)
        cf = self.cf_problems(user.submissions)
        r = user.rating if user.rating and user.rating > 0 else self.cfg["analysis"]["unrated_rating"]
        level = max(800, min(3500, int(round(r / 100.0)) * 100))
        selected = rating or level
        per_rung = self.cfg["recommender"].get("ladder_per_rung", 40)
        problems, summary = rec.ladder(cf, selected, per_rung, tag)
        tags = sorted({t for p in cf for t in p.tags if not t.startswith("*")})
        return LadderResponse(
            meta=self._meta(user), handle=user.handle, rating_used=r, selected_rating=selected, tag=tag,
            suggested=[x for x in (level, level + 100, level + 200) if x <= 3500],
            rungs=[LadderRung(rating=k, solved=v[0], total=v[1]) for k, v in sorted(summary.items())],
            problems=problems, tags=tags,
        )

    def _excluded(self, handle: str, today: date) -> tuple[set[str], set[str]]:
        """(keys shown within no_repeat_days and not skipped, keys skipped today)."""
        days = self.cfg["recommender"]["no_repeat_days"]
        since = today - timedelta(days=days)
        shown: set[str] = set()
        for row in self.db.scalars(select(DailySet).where(DailySet.handle == handle, DailySet.day >= since)):
            shown.update(json.loads(row.shown))
        skipped_window: set[str] = set()
        skipped_today: set[str] = set()
        start_today = datetime.combine(today, datetime.min.time())
        for s in self.db.scalars(select(Skip).where(Skip.handle == handle, Skip.skipped_at >= datetime.combine(since, datetime.min.time()))):
            k = f"{s.source}:{s.problem_id}"
            skipped_window.add(k)
            if s.skipped_at >= start_today:
                skipped_today.add(k)
        return (shown - skipped_window) | skipped_today, skipped_today

    def daily(self, ctx: rec.RecContext) -> list[Recommendation]:
        handle, today = ctx.handle, ctx.now.date()
        row = self.db.get(DailySet, (handle, today))
        exclude, skipped_today = self._excluded(handle, today)
        pools = {p.key: p for p in ctx.cf + ctx.cses}
        kept: list[Recommendation | None] = [None] * len(rec.SLOTS)
        if row:
            for i, slot in enumerate(json.loads(row.payload)):
                if slot is None or slot["key"] in skipped_today or slot["key"] not in pools or i >= len(kept):
                    continue
                p = pools[slot["key"]]
                kept[i] = Recommendation(**{**slot["rec"], "problem": p.model_dump()})
        ctx.exclude = frozenset(exclude - {r.problem.key for r in kept if r})
        daily = rec.build_daily(ctx, kept)
        payload = [{"key": r.problem.key, "rec": r.model_dump(exclude={"problem"})} for r in daily]
        shown = set(json.loads(row.shown)) if row else set()
        shown.update(r.problem.key for r in daily)
        if row:
            row.payload, row.shown = json.dumps(payload), json.dumps(sorted(shown))
        else:
            self.db.add(DailySet(handle=handle, day=today, payload=json.dumps(payload), shown=json.dumps(sorted(shown))))
        self.db.commit()
        return daily

    def recommendations(self, handle: str) -> RecommendationsResponse:
        user = self.user(handle)
        ctx, cf = self._context(user)
        daily = self.daily(ctx)
        ctx.exclude = frozenset()
        return RecommendationsResponse(
            meta=self._meta(user), handle=user.handle, rating_used=ctx.r, beginner_mode=ctx.beginner,
            daily=daily, topic_paths=rec.topic_paths(ctx),
            upsolve=rec.upsolve_queue(user.submissions, {p.id: p for p in cf}, self.contest_names()),
        )

    def topic(self, handle: str, tag: str) -> TopicResponse:
        user = self.user(handle)
        ctx, _ = self._context(user)
        return TopicResponse(meta=self._meta(user), handle=user.handle, stat=ctx.stats.get(tag), path=rec.topic_path(tag, ctx))

    def skip(self, handle: str, source: str, problem_id: str) -> None:
        self.db.add(Skip(handle=handle.lower(), source=source, problem_id=problem_id, skipped_at=utcnow()))
        self.db.commit()

    # ------------------------------------------------------------------ CSES list / progress
    def cses_list(self, handle: str | None) -> CsesListResponse:
        problems = self.cses_problems(handle) if handle else self.cses_source.problems()
        sections: dict[str, list[Problem]] = {}
        for p in problems:
            sections.setdefault(p.section or "Other", []).append(p)
        return CsesListResponse(
            fetched_at=self.cses_source.store.fetched_at(),
            sections=[CsesSection(name=n, solved=sum(p.solved_by_me for p in ps), total=len(ps), problems=ps) for n, ps in sections.items()],
        )

    def progress(self, handle: str) -> ProgressResponse:
        user = self.user(handle)
        key = user.handle.lower()
        cf_days: list[date] = []
        first: dict[str, int] = {}
        for s in user.submissions:
            if s.get("verdict") == "OK":
                pid = f"{s['problem'].get('contestId')}{s['problem'].get('index')}"
                first[pid] = min(first.get(pid, s["creationTimeSeconds"]), s["creationTimeSeconds"])
        cf_days = [datetime.fromtimestamp(t, tz=timezone.utc).date() for t in first.values()]
        cses_days = [r.solved_at.date() for r in self.cses_source.solved_rows(key)]

        today = utcnow().date()
        weeks = 26
        start = today - timedelta(days=today.weekday()) - timedelta(weeks=weeks - 1)
        buckets = {start + timedelta(weeks=i): [0, 0] for i in range(weeks)}
        for d, idx in [(d, 0) for d in cf_days] + [(d, 1) for d in cses_days]:
            if d >= start:
                buckets[d - timedelta(days=d.weekday())][idx] += 1

        all_days = set(cf_days) | set(cses_days)
        cur = 0
        d = today if today in all_days else today - timedelta(days=1)
        while d in all_days:
            cur += 1
            d -= timedelta(days=1)
        longest, run, prev = 0, 0, None
        for d in sorted(all_days):
            run = run + 1 if prev and (d - prev).days == 1 else 1
            longest, prev = max(longest, run), d

        snaps: dict[date, dict[str, float]] = defaultdict(dict)
        for row in self.db.scalars(select(TagSnapshot).where(TagSnapshot.handle == key).order_by(TagSnapshot.day)):
            snaps[row.day][row.tag] = row.weakness
        per_day: dict[date, int] = defaultdict(int)
        for d in cf_days + cses_days:
            per_day[d] += 1
        year_ago = today - timedelta(days=364)
        daily_counts = [DayCount(day=year_ago + timedelta(days=i), count=per_day.get(year_ago + timedelta(days=i), 0)) for i in range(365)]
        return ProgressResponse(
            daily_counts=daily_counts, total_active_days=len(all_days),
            meta=self._meta(user), handle=user.handle, current_streak=cur, longest_streak=longest,
            solved_per_week=[WeekBucket(week_start=k, codeforces=v[0], cses=v[1]) for k, v in sorted(buckets.items())],
            snapshots=[SnapshotPoint(day=k, weakness=v) for k, v in sorted(snaps.items())],
        )
