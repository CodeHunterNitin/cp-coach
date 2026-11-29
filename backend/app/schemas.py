"""Pydantic response / request models for every endpoint."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from .sources.base import Problem, SourceName

Classification = Literal["weak", "developing", "strong"]


class Meta(BaseModel):
    stale: bool = False
    stale_message: str | None = None
    fetched_at: datetime | None = None


class ContestPoint(BaseModel):
    contest_id: int
    contest_name: str
    rank: int
    old_rating: int
    new_rating: int
    time: int  # unix seconds


class RatingBucket(BaseModel):
    rating: int
    count: int


class ProfileResponse(BaseModel):
    meta: Meta
    handle: str
    rating: int | None
    max_rating: int | None
    rank: str | None
    max_rank: str | None
    avatar: str | None = None
    contests: list[ContestPoint]
    total_submissions: int
    total_solved_cf: int
    total_solved_cses: int
    solved_by_rating: list[RatingBucket]


class TagStat(BaseModel):
    tag: str
    solved: int = Field(description="s_t: distinct problems solved (CF + ticked CSES)")
    solved_cf: int
    solved_cses: int
    submissions: int
    fail_rate: float = Field(description="f_t")
    avg_rating: float | None = Field(description="R_t, CF only")
    days_since_last: float | None = Field(description="Δ_t, None if never solved")
    share_at_level: float = Field(description="p_t")
    my_share: float = Field(description="q_t")
    expected_solved: float = Field(description="p_t * total solved: 'typical for your level'")
    g: float
    f: float
    h: float
    d: float
    weakness: float = Field(description="W_t")
    strength: float = Field(description="1 - W_t")
    classification: Classification


class AnalysisResponse(BaseModel):
    meta: Meta
    handle: str
    rating_used: int
    unrated: bool
    total_solved: int
    tags: list[TagStat]
    weak: list[str]
    developing: list[str]
    strong: list[str]


class Recommendation(BaseModel):
    problem: Problem
    kind: Literal["cses", "cf", "stretch", "learn", "apply", "upsolve"]
    score: float
    reason: str
    tag: str | None = None
    resource_url: str | None = None
    resource_name: str | None = None


class TopicPath(BaseModel):
    tag: str
    weakness: float
    classification: Classification
    resource_url: str | None
    resource_name: str | None
    learn: list[Recommendation]
    learn_solved: int
    apply_unlocked: bool
    apply: list[Recommendation]


class UpsolveItem(BaseModel):
    problem: Problem
    contest_name: str | None
    last_attempt: int
    attempts: int


class RecommendationsResponse(BaseModel):
    meta: Meta
    handle: str
    rating_used: int
    beginner_mode: bool
    daily: list[Recommendation]
    topic_paths: list[TopicPath]
    upsolve: list[UpsolveItem]


class TopicResponse(BaseModel):
    meta: Meta
    handle: str
    stat: TagStat | None
    path: TopicPath


class CsesProblemOut(BaseModel):
    problem: Problem


class CsesSection(BaseModel):
    name: str
    solved: int
    total: int
    problems: list[Problem]


class CsesListResponse(BaseModel):
    fetched_at: datetime | None
    sections: list[CsesSection]


class WeekBucket(BaseModel):
    week_start: date
    codeforces: int
    cses: int


class SnapshotPoint(BaseModel):
    day: date
    weakness: dict[str, float]


class DayCount(BaseModel):
    day: date
    count: int


class ProgressResponse(BaseModel):
    meta: Meta
    handle: str
    current_streak: int
    longest_streak: int
    solved_per_week: list[WeekBucket]
    snapshots: list[SnapshotPoint]
    daily_counts: list[DayCount] = Field(default_factory=list, description="solves per day, last 365 days")
    total_active_days: int = 0


class LadderRung(BaseModel):
    rating: int
    solved: int
    total: int


class LadderResponse(BaseModel):
    meta: Meta
    handle: str
    rating_used: int
    selected_rating: int
    tag: str | None
    suggested: list[int] = Field(description="rungs that match your level: r .. r+200")
    rungs: list[LadderRung]
    problems: list[Problem]
    tags: list[str] = Field(description="tags available for filtering")


# ---- requests
class CsesMarkRequest(BaseModel):
    problemId: str
    solved: bool


class SkipRequest(BaseModel):
    source: SourceName
    problemId: str


class CsesImportRequest(BaseModel):
    csesUserId: str


class CsesImportResponse(BaseModel):
    readable: bool
    imported: int
    message: str


class OkResponse(BaseModel):
    ok: bool = True
    message: str | None = None


class RefreshResponse(BaseModel):
    ok: bool
    submissions: int
    fetched_at: datetime


class CsesRefreshResponse(BaseModel):
    ok: bool
    problems: int
    fetched_at: datetime
    message: str


# ---- per-problem extras
class HintResponse(BaseModel):
    source: SourceName
    id: str
    title: str
    hints: list[str] = Field(description="3 hints, general to specific, built from topics and difficulty")
    expected_minutes: int | None
    solution_url: str
    note: str


# ---- notes
class NoteIn(BaseModel):
    source: SourceName
    problemId: str
    title: str = ""
    url: str = ""
    text: str = ""


class NoteOut(BaseModel):
    source: SourceName
    problem_id: str
    title: str
    url: str
    text: str
    updated_at: datetime


class NotesResponse(BaseModel):
    notes: list[NoteOut]


# ---- spaced repetition
class ReviewIn(BaseModel):
    source: SourceName
    problemId: str


class ReviewGradeIn(ReviewIn):
    grade: Literal["again", "hard", "good", "easy"]


class ReviewCardOut(BaseModel):
    source: SourceName
    problem_id: str
    title: str
    url: str
    rating: int | None
    tags: list[str]
    ease: float
    interval_days: int
    reps: int
    lapses: int
    due: date
    last_reviewed: date | None


class ReviewResponse(BaseModel):
    due: list[ReviewCardOut]
    upcoming: list[ReviewCardOut]
    total: int
    reviewed_today: int


# ---- contests, reminders, rating plan
class UpcomingContest(BaseModel):
    id: int
    name: str
    start: int
    duration: int
    kind: str
    rated_for_you: bool
    reminder_minutes: int | None
    url: str
    calendar_url: str


class WeeklyTarget(BaseModel):
    label: str
    count: int


class Milestone(BaseModel):
    contest_id: int
    name: str
    start: int
    projected_rating: int


class RatingPlan(BaseModel):
    target: int
    gap: int
    avg_gain: float
    contests_needed: int
    practice_band: list[int]
    weekly_targets: list[WeeklyTarget]
    milestones: list[Milestone]
    checklist: list[str]


class ContestsResponse(BaseModel):
    meta: Meta
    handle: str
    rating: int
    target: int
    target_is_default: bool
    plan: RatingPlan
    upcoming: list[UpcomingContest]


class GoalIn(BaseModel):
    target: int = Field(ge=800, le=4000)


class ReminderIn(BaseModel):
    contestId: int
    minutesBefore: int | None = Field(default=60, description="None removes the reminder")


# ---- weekly report
class TagCount(BaseModel):
    tag: str
    count: int


class ReportProblem(BaseModel):
    source: SourceName
    id: str
    title: str
    url: str
    rating: int | None


class ReportContest(BaseModel):
    name: str
    rank: int
    delta: int
    new_rating: int


class TagChange(BaseModel):
    tag: str
    before: float
    after: float


class WeeklyReport(BaseModel):
    meta: Meta
    handle: str
    weeks_ago: int
    week_start: date
    week_end: date
    solved_cf: int
    solved_cses: int
    solved_total: int
    prev_total: int
    submissions: int
    accept_rate: float | None
    active_days: int
    daily: list[DayCount]
    by_tag: list[TagCount]
    by_band: dict[str, int]
    avg_rating: int | None
    hardest: ReportProblem | None
    contests: list[ReportContest]
    rating_change: int
    improved: list[TagChange]
    worsened: list[TagChange]
    highlights: list[str]
    next_focus: list[str]
    target_next_week: int


# ---- topic guides
class GuideOut(BaseModel):
    tag: str
    title: str
    summary: str
    recognise: list[str]
    key_ideas: list[str]
    pitfalls: list[str]
    resources: list[list[str]]


class GuidesResponse(BaseModel):
    guides: list[GuideOut]
