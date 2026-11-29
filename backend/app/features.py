"""Notes, spaced repetition, hints, weekly report, contests/reminders and rating plan (service layer)."""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select

from . import plan as planmod
from . import srs
from .db import ContestReminder, Goal, Note, ReviewCard, TagSnapshot
from .extras import expected_minutes, hints_for, solution_url
from .guides import GUIDES
from .report import week_bounds, weekly_report
from .schemas import (
    ContestsResponse,
    GuideOut,
    GuidesResponse,
    HintResponse,
    NoteOut,
    NotesResponse,
    RatingPlan,
    ReviewCardOut,
    ReviewResponse,
    UpcomingContest,
    WeeklyReport,
)
from .service import Coach, utcnow
from .sources.base import Problem
from .sources.codeforces import CodeforcesError


def _key(handle: str) -> str:
    return handle.lower()


class Features:
    def __init__(self, coach: Coach) -> None:
        self.c = coach
        self.db = coach.db

    # ------------------------------------------------------------------ problem lookup
    def find_problem(self, source: str, problem_id: str) -> Problem:
        pool = self.c.cf_source.problems() if source == "codeforces" else self.c.cses_source.problems()
        for p in pool:
            if p.id == problem_id:
                return p
        raise HTTPException(404, f"Unknown {source} problem {problem_id}")

    def _rating(self, handle: str | None) -> int:
        if not handle:
            return self.c.cfg["analysis"]["unrated_rating"]
        try:
            r = self.c.client.user_info(handle).data[0].get("rating")
        except CodeforcesError:
            r = None
        return r if r and r > 0 else self.c.cfg["analysis"]["unrated_rating"]

    # ------------------------------------------------------------------ hints
    def hints(self, source: str, problem_id: str, handle: str | None) -> HintResponse:
        p = self.find_problem(source, problem_id)
        return HintResponse(
            source=p.source, id=p.id, title=p.title, hints=hints_for(p),
            expected_minutes=expected_minutes(p.rating, self._rating(handle)),
            solution_url=solution_url(p),
            note="Hints come from the problem's topics and difficulty, not its statement.",
        )

    # ------------------------------------------------------------------ notes
    def notes(self, handle: str) -> NotesResponse:
        rows = self.db.scalars(select(Note).where(Note.handle == _key(handle)).order_by(Note.updated_at.desc()))
        return NotesResponse(notes=[NoteOut(source=n.source, problem_id=n.problem_id, title=n.title, url=n.url, text=n.text, updated_at=n.updated_at) for n in rows])  # type: ignore[arg-type]

    def save_note(self, handle: str, source: str, problem_id: str, title: str, url: str, text: str) -> None:
        row = self.db.get(Note, (_key(handle), source, problem_id))
        if not text.strip():
            if row:
                self.db.delete(row)
        elif row:
            row.text, row.updated_at = text, utcnow()
            row.title, row.url = title or row.title, url or row.url
        else:
            self.db.add(Note(handle=_key(handle), source=source, problem_id=problem_id, title=title, url=url, text=text, updated_at=utcnow()))
        self.db.commit()

    # ------------------------------------------------------------------ spaced repetition
    @staticmethod
    def _card_out(c: ReviewCard) -> ReviewCardOut:
        return ReviewCardOut(
            source=c.source, problem_id=c.problem_id, title=c.title, url=c.url, rating=c.rating,  # type: ignore[arg-type]
            tags=json.loads(c.tags), ease=c.ease, interval_days=c.interval_days, reps=c.reps, lapses=c.lapses,
            due=c.due, last_reviewed=c.last_reviewed,
        )

    def review(self, handle: str) -> ReviewResponse:
        today = utcnow().date()
        cards = list(self.db.scalars(select(ReviewCard).where(ReviewCard.handle == _key(handle)).order_by(ReviewCard.due)))
        return ReviewResponse(
            due=[self._card_out(c) for c in cards if c.due <= today],
            upcoming=[self._card_out(c) for c in cards if c.due > today][:30],
            total=len(cards),
            reviewed_today=sum(1 for c in cards if c.last_reviewed == today),
        )

    def add_card(self, handle: str, problem: Problem) -> bool:
        if self.db.get(ReviewCard, (_key(handle), problem.source, problem.id)):
            return False
        s, due = srs.new_card(utcnow().date())
        self.db.add(ReviewCard(
            handle=_key(handle), source=problem.source, problem_id=problem.id, title=problem.title, url=problem.url,
            rating=problem.rating, tags=json.dumps(problem.tags), ease=s.ease, interval_days=s.interval_days,
            reps=s.reps, lapses=s.lapses, due=due, created_at=utcnow(),
        ))
        self.db.commit()
        return True

    def remove_card(self, handle: str, source: str, problem_id: str) -> None:
        row = self.db.get(ReviewCard, (_key(handle), source, problem_id))
        if row:
            self.db.delete(row)
            self.db.commit()

    def grade_card(self, handle: str, source: str, problem_id: str, grade: srs.Grade) -> ReviewCardOut:
        row = self.db.get(ReviewCard, (_key(handle), source, problem_id))
        if row is None:
            raise HTTPException(404, "That problem isn't in your review deck")
        today = utcnow().date()
        s, due = srs.grade(srs.Schedule(row.ease, row.interval_days, row.reps, row.lapses), grade, today)
        row.ease, row.interval_days, row.reps, row.lapses, row.due, row.last_reviewed = s.ease, s.interval_days, s.reps, s.lapses, due, today
        self.db.commit()
        return self._card_out(row)

    # ------------------------------------------------------------------ weekly report
    def report(self, handle: str, weeks_ago: int) -> WeeklyReport:
        user = self.c.user(handle)
        cses = self.c.cses_problems(user.handle)
        snaps: dict[date, dict[str, float]] = defaultdict(dict)
        for row in self.db.scalars(select(TagSnapshot).where(TagSnapshot.handle == _key(user.handle))):
            snaps[row.day][row.tag] = row.weakness
        analysis = self.c.analysis(user.handle)
        rating = analysis.rating_used
        start, end = week_bounds(utcnow().date(), weeks_ago)
        data = weekly_report(
            user.submissions, self.c.cses_solved_with_time(user.handle, cses), user.rating_history, snaps,
            rating, analysis.weak or [t.tag for t in analysis.tags[:3]], start, end,
        )
        return WeeklyReport(meta=self.c._meta(user), handle=user.handle, weeks_ago=weeks_ago, **data)

    # ------------------------------------------------------------------ contests, reminders, plan
    def _upcoming_raw(self) -> list[dict]:
        now = int(datetime.now(timezone.utc).timestamp())
        try:
            contests = self.c.client.contests().data
        except CodeforcesError:
            return []
        up = [c for c in contests if c.get("startTimeSeconds", 0) + c.get("durationSeconds", 0) > now and c.get("phase") in ("BEFORE", "CODING")]
        return sorted(up, key=lambda c: c["startTimeSeconds"])

    def contests(self, handle: str) -> ContestsResponse:
        user = self.c.user(handle)
        rating = user.rating if user.rating and user.rating > 0 else self.c.cfg["analysis"]["unrated_rating"]
        reminders = {r.contest_id: r.minutes_before for r in self.db.scalars(select(ContestReminder).where(ContestReminder.handle == _key(user.handle)))}
        upcoming = [
            UpcomingContest(
                id=c["id"], name=c["name"], start=c["startTimeSeconds"], duration=c["durationSeconds"],
                kind=planmod.contest_kind(c["name"]), rated_for_you=planmod.rated_for(c["name"], rating),
                reminder_minutes=reminders.get(c["id"]), url=f"https://codeforces.com/contests/{c['id']}",
                calendar_url=planmod.calendar_url(c["name"], c["startTimeSeconds"], c["durationSeconds"], c["id"]),
            )
            for c in self._upcoming_raw()
        ]
        goal = self.db.get(Goal, _key(user.handle))
        target = goal.target_rating if goal else planmod.default_target(rating)
        plan = planmod.build_plan(rating, target, user.rating_history, [u.model_dump() for u in upcoming])
        return ContestsResponse(
            meta=self.c._meta(user), handle=user.handle, rating=rating, target=target, target_is_default=goal is None,
            plan=RatingPlan(**plan), upcoming=upcoming,
        )

    def set_goal(self, handle: str, target: int) -> None:
        row = self.db.get(Goal, _key(handle))
        if row:
            row.target_rating, row.updated_at = target, utcnow()
        else:
            self.db.add(Goal(handle=_key(handle), target_rating=target, updated_at=utcnow()))
        self.db.commit()

    def set_reminder(self, handle: str, contest_id: int, minutes: int | None) -> None:
        row = self.db.get(ContestReminder, (_key(handle), contest_id))
        if minutes is None:
            if row:
                self.db.delete(row)
        elif row:
            row.minutes_before = minutes
        else:
            self.db.add(ContestReminder(handle=_key(handle), contest_id=contest_id, minutes_before=minutes, created_at=utcnow()))
        self.db.commit()

    def contest_ics(self, contest_id: int, minutes: int) -> tuple[str, str]:
        for c in self._upcoming_raw():
            if c["id"] == contest_id:
                return c["name"], planmod.ics(c["name"], c["startTimeSeconds"], c["durationSeconds"], contest_id, minutes)
        raise HTTPException(404, "That contest isn't upcoming")


def guides() -> GuidesResponse:
    return GuidesResponse(guides=[GuideOut(tag=t, **{**g, "resources": [list(r) for r in g["resources"]]}) for t, g in GUIDES.items()])
