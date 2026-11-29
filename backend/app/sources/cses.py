"""CSES problem set: scraper/parser, estimated ratings, tag mapping, stats import, CsesSource."""
from __future__ import annotations

import json
import logging
import math
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import DATA_DIR, get_config
from ..db import CsesSolved
from .base import Problem, ProblemSource

log = logging.getLogger("cp_coach.cses")

PROBLEMS_FILE = "cses_problems.json"
TAG_MAP_FILE = "cses_tag_map.json"
PROBLEM_TAGS_FILE = "cses_problem_tags.json"
TASK_URL = "https://cses.fi/problemset/task/{id}"
_TASK_HREF = re.compile(r"/problemset/task/(\d+)")
_DETAIL = re.compile(r"(\d+)\s*/\s*(\d+)")


class CsesLayoutError(Exception):
    """The CSES page no longer looks like we expect."""


class CsesRefreshTooSoon(Exception):
    def __init__(self, fetched_at: datetime, next_allowed: datetime) -> None:
        super().__init__(f"CSES list was fetched at {fetched_at:%Y-%m-%d %H:%M} UTC; next refresh allowed after {next_allowed:%Y-%m-%d %H:%M} UTC")
        self.fetched_at = fetched_at
        self.next_allowed = next_allowed


@dataclass
class RawCsesProblem:
    id: str
    title: str
    section: str
    solvers: int
    attempts: int


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ---------------------------------------------------------------------- parsing
def parse_problemset(html: str) -> list[RawCsesProblem]:
    """Parse https://cses.fi/problemset/ into problems. Raises CsesLayoutError on surprises."""
    soup = BeautifulSoup(html, "html.parser")
    content = soup.select_one("div.content") or soup
    problems: list[RawCsesProblem] = []
    seen: set[str] = set()
    for h2 in content.find_all("h2"):
        section = h2.get_text(strip=True)
        task_list = h2.find_next_sibling("ul")
        if task_list is None or "task-list" not in (task_list.get("class") or []):
            continue
        for li in task_list.find_all("li", class_="task"):
            a = li.find("a", href=_TASK_HREF)
            detail = li.find("span", class_="detail")
            if a is None or detail is None:
                continue
            m_id = _TASK_HREF.search(a["href"])
            m_det = _DETAIL.search(detail.get_text())
            if not m_id or not m_det:
                continue
            pid = m_id.group(1)
            if pid in seen:
                continue
            seen.add(pid)
            problems.append(
                RawCsesProblem(
                    id=pid,
                    title=a.get_text(strip=True),
                    section=section,
                    solvers=int(m_det.group(1)),
                    attempts=int(m_det.group(2)),
                )
            )
    if len(problems) < 50:
        raise CsesLayoutError(f"Only {len(problems)} CSES problems parsed; layout probably changed")
    return problems


def round_to_100(x: float) -> int:
    return int(math.floor(x / 100.0 + 0.5) * 100)


def estimate_ratings(problems: list[RawCsesProblem]) -> dict[str, int]:
    """R_hat = round100(800 + 1800 * D), D = 1 - percentile of solver count within the section."""
    cfg = get_config()["cses"]
    lo, hi, span = cfg["min_rating"], cfg["max_rating"], cfg["rating_span"]
    by_section: dict[str, list[RawCsesProblem]] = {}
    for p in problems:
        by_section.setdefault(p.section, []).append(p)
    out: dict[str, int] = {}
    for items in by_section.values():
        n = len(items)
        counts = sorted(p.solvers for p in items)
        for p in items:
            if n == 1:
                pct = 1.0
            else:
                # fraction of other problems in the section with strictly fewer solvers
                fewer = sum(1 for c in counts if c < p.solvers)
                pct = fewer / (n - 1)
            d = 1.0 - pct
            out[p.id] = max(lo, min(hi, round_to_100(lo + span * d)))
    return out


# ---------------------------------------------------------------------- tags
def _load_json(name: str, default: Any) -> Any:
    path = DATA_DIR / name
    if not path.exists():
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load_tag_map() -> dict[str, list[str]]:
    return {k: v for k, v in _load_json(TAG_MAP_FILE, {}).items() if not k.startswith("_")}


def load_problem_tags() -> dict[str, list[str]]:
    return {k: v for k, v in _load_json(PROBLEM_TAGS_FILE, {}).items() if not k.startswith("_")}


def tags_for(problem_id: str, section: str, tag_map: dict[str, list[str]], overrides: dict[str, list[str]]) -> list[str]:
    if problem_id in overrides:
        return list(overrides[problem_id])
    return list(tag_map.get(section, []))


# ---------------------------------------------------------------------- storage
class CsesStore:
    """data/cses_problems.json: the parsed list plus its fetch time."""

    def __init__(self, data_dir: Path | None = None, http: httpx.Client | None = None) -> None:
        self.data_dir = data_dir or DATA_DIR
        self.path = self.data_dir / PROBLEMS_FILE
        self.http = http
        self.cfg = get_config()["cses"]

    def load(self) -> dict[str, Any] | None:
        if not self.path.exists():
            return None
        with open(self.path, encoding="utf-8") as fh:
            return json.load(fh)

    def fetched_at(self) -> datetime | None:
        data = self.load()
        return datetime.fromisoformat(data["fetched_at"]) if data else None

    def save(self, problems: list[RawCsesProblem], fetched_at: datetime) -> dict[str, Any]:
        ratings = estimate_ratings(problems)
        data = {
            "fetched_at": fetched_at.isoformat(timespec="seconds"),
            "source": self.cfg["problemset_url"],
            "problems": [
                {
                    "id": p.id,
                    "title": p.title,
                    "url": TASK_URL.format(id=p.id),
                    "section": p.section,
                    "solvers": p.solvers,
                    "attempts": p.attempts,
                    "estimated_rating": ratings[p.id],
                }
                for p in problems
            ],
        }
        self.data_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=1, ensure_ascii=False)
        tmp.replace(self.path)
        return data

    def refresh(self, force: bool = False, now: datetime | None = None) -> dict[str, Any]:
        """Fetch + parse the CSES list. Refuses if the saved copy is < refresh_min_days old.

        If the page layout changed, the last saved JSON is kept and a warning logged.
        """
        now = now or _utcnow()
        existing = self.load()
        if existing and not force:
            fetched = datetime.fromisoformat(existing["fetched_at"])
            next_allowed = fetched + timedelta(days=self.cfg["refresh_min_days"])
            if now < next_allowed:
                raise CsesRefreshTooSoon(fetched, next_allowed)
        http = self.http or httpx.Client(timeout=30, headers={"User-Agent": "cp-coach/1.0"})
        resp = http.get(self.cfg["problemset_url"])
        resp.raise_for_status()
        try:
            problems = parse_problemset(resp.text)
        except CsesLayoutError as exc:
            log.warning("CSES layout changed, keeping last saved list: %s", exc)
            if existing:
                return existing
            raise
        return self.save(problems, now)

    def ensure(self) -> dict[str, Any]:
        """Return the saved list, fetching it once if it does not exist yet."""
        data = self.load()
        if data is None:
            data = self.refresh(force=True)
        return data


# ---------------------------------------------------------------------- import of a user's solved list
@dataclass
class ImportResult:
    readable: bool
    solved_ids: list[str]
    message: str


def parse_user_stats(html: str) -> ImportResult:
    """Parse https://cses.fi/problemset/user/{id}/ . As of 2026 this page requires login."""
    soup = BeautifulSoup(html, "html.parser")
    content = soup.select_one("div.content") or soup
    text = content.get_text(" ", strip=True)
    if "login" in text.lower() and not content.find("a", href=_TASK_HREF):
        return ImportResult(False, [], "CSES only shows a user's statistics to logged-in users, so they can't be imported automatically. Tick the problems you've solved on the CSES page instead.")
    solved: list[str] = []
    for a in content.find_all("a", href=_TASK_HREF):
        classes = a.get("class") or []
        if "full" in classes:
            m = _TASK_HREF.search(a["href"])
            if m:
                solved.append(m.group(1))
    if not solved and not content.find("a", href=_TASK_HREF):
        return ImportResult(False, [], "The CSES statistics page didn't contain a problem table (wrong user ID, or the page layout changed). Use manual ticking instead.")
    return ImportResult(True, sorted(set(solved)), f"Imported {len(set(solved))} solved CSES problems.")


def fetch_user_stats(user_id: str, http: httpx.Client | None = None) -> ImportResult:
    if not user_id.isdigit():
        return ImportResult(False, [], "A CSES user ID is the number in your profile URL, e.g. cses.fi/user/12345.")
    url = get_config()["cses"]["user_stats_url"].format(user_id=user_id)
    http = http or httpx.Client(timeout=30, headers={"User-Agent": "cp-coach/1.0"}, follow_redirects=True)
    try:
        resp = http.get(url)
    except httpx.HTTPError as exc:
        return ImportResult(False, [], f"Couldn't reach CSES ({exc}). Use manual ticking instead.")
    if resp.status_code != 200:
        return ImportResult(False, [], f"CSES answered HTTP {resp.status_code}. Use manual ticking instead.")
    return parse_user_stats(resp.text)


# ---------------------------------------------------------------------- source
class CsesSource(ProblemSource):
    name = "cses"

    def __init__(self, db: Session, store: CsesStore | None = None) -> None:
        self.db = db
        self.store = store or CsesStore()

    def problems(self) -> list[Problem]:
        data = self.store.load()
        if data is None:
            try:
                data = self.store.ensure()
            except Exception as exc:  # noqa: BLE001 - CSES down and nothing saved yet
                log.warning("No CSES list available: %s", exc)
                return []
        tag_map, overrides = load_tag_map(), load_problem_tags()
        return [
            Problem(
                source="cses",
                id=p["id"],
                title=p["title"],
                url=p["url"],
                rating=p["estimated_rating"],
                rating_is_estimate=True,
                tags=tags_for(p["id"], p["section"], tag_map, overrides),
                section=p["section"],
                solvers=p["solvers"],
                attempts=p["attempts"],
            )
            for p in data["problems"]
        ]

    def solved_rows(self, handle: str) -> list[CsesSolved]:
        return list(self.db.scalars(select(CsesSolved).where(CsesSolved.handle == handle.lower())))

    def solved_ids(self, handle: str) -> set[str]:
        return {r.problem_id for r in self.solved_rows(handle)}

    def set_solved(self, handle: str, problem_id: str, solved: bool, origin: str = "manual") -> None:
        handle = handle.lower()
        row = self.db.scalar(select(CsesSolved).where(CsesSolved.handle == handle, CsesSolved.problem_id == problem_id))
        if solved and row is None:
            self.db.add(CsesSolved(handle=handle, problem_id=problem_id, solved_at=_utcnow(), origin=origin))
        elif not solved and row is not None:
            self.db.delete(row)
        self.db.commit()
