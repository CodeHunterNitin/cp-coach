from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import get_config  # noqa: E402
from app.sources.base import Problem  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"
NOW = datetime(2026, 11, 26, 12, 0, 0)


@pytest.fixture
def cfg() -> dict[str, Any]:
    return get_config()


def cf(pid: str, rating: int | None, tags: list[str], solved: bool = False, start: int | None = None, solvers: int = 1000) -> Problem:
    contest = int("".join(ch for ch in pid if ch.isdigit()))
    return Problem(
        source="codeforces", id=pid, title=f"CF {pid}", url=f"https://codeforces.com/problemset/problem/{contest}/{pid[-1]}",
        rating=rating, tags=tags, solved_by_me=solved, contest_id=contest, contest_start=start, solvers=solvers,
    )


def cses(pid: str, rating: int, tags: list[str], section: str, solvers: int, solved: bool = False) -> Problem:
    return Problem(
        source="cses", id=pid, title=f"CSES {pid}", url=f"https://cses.fi/problemset/task/{pid}", rating=rating,
        rating_is_estimate=True, tags=tags, section=section, solvers=solvers, attempts=solvers + 10, solved_by_me=solved,
    )


def sub(contest: int, index: str, tags: list[str], rating: int | None, verdict: str, t: int, ptype: str = "PRACTICE") -> dict[str, Any]:
    return {
        "problem": {"contestId": contest, "index": index, "name": f"P{contest}{index}", "tags": tags, "rating": rating},
        "verdict": verdict,
        "creationTimeSeconds": t,
        "author": {"participantType": ptype},
    }
