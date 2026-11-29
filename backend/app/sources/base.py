"""Common Problem model and the ProblemSource interface."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Literal

from pydantic import BaseModel, Field

SourceName = Literal["codeforces", "cses"]


class Problem(BaseModel):
    source: SourceName
    id: str
    title: str
    url: str
    rating: int | None = None
    rating_is_estimate: bool = False
    tags: list[str] = Field(default_factory=list)
    solved_by_me: bool = False
    # Source-specific extras (optional, used by the recommender / UI).
    contest_id: int | None = None
    contest_start: int | None = None  # unix seconds, Codeforces only
    section: str | None = None        # CSES only
    solvers: int | None = None        # CSES: users who solved it; CF: solvedCount
    attempts: int | None = None       # CSES: users who attempted it

    @property
    def key(self) -> str:
        return f"{self.source}:{self.id}"


class ProblemSource(ABC):
    """A place problems come from. Implementations: CodeforcesSource, CsesSource."""

    name: SourceName

    @abstractmethod
    def problems(self) -> list[Problem]:
        """All problems from this source (solved_by_me left False)."""

    @abstractmethod
    def solved_ids(self, handle: str) -> set[str]:
        """Problem ids (source-local) the given user has solved."""

    def problems_for(self, handle: str) -> list[Problem]:
        solved = self.solved_ids(handle)
        return [p.model_copy(update={"solved_by_me": p.id in solved}) for p in self.problems()]
