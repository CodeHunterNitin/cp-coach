"""Codeforces API client (rate-limited, retrying, SQLite-cached) and CodeforcesSource."""
from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import httpx
from sqlalchemy.orm import Session

from ..config import get_config
from ..db import ApiCache
from .base import Problem, ProblemSource

log = logging.getLogger("cp_coach.codeforces")


class CodeforcesError(Exception):
    pass


class HandleNotFoundError(CodeforcesError):
    def __init__(self, handle: str) -> None:
        super().__init__(f"Codeforces handle '{handle}' was not found")
        self.handle = handle


class CodeforcesUnavailableError(CodeforcesError):
    """Codeforces could not be reached and nothing is cached."""


@dataclass
class CfResult:
    data: Any
    stale: bool
    fetched_at: datetime


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class _RateLimiter:
    def __init__(self, interval: float, sleep: Callable[[float], None] = time.sleep) -> None:
        self.interval = interval
        self.sleep = sleep
        self._lock = threading.Lock()
        self._last = 0.0

    def wait(self, sleep: Callable[[float], None] | None = None) -> None:
        with self._lock:
            delta = time.monotonic() - self._last
            if delta < self.interval:
                (sleep or self.sleep)(self.interval - delta)
            self._last = time.monotonic()


_limiter: _RateLimiter | None = None


def _get_limiter() -> _RateLimiter:
    global _limiter
    if _limiter is None:
        _limiter = _RateLimiter(get_config()["codeforces"]["min_request_interval_seconds"])
    return _limiter


class CodeforcesClient:
    def __init__(
        self,
        session: Session,
        http: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        cfg = get_config()
        self.cfg = cfg["codeforces"]
        self.cache_cfg = cfg["cache"]
        self.db = session
        self.http = http or httpx.Client(timeout=self.cfg["timeout_seconds"], headers={"User-Agent": "cp-coach/1.0"})
        self.sleep = sleep
        self.limiter = _get_limiter()

    # ------------------------------------------------------------------ raw HTTP
    def _request(self, method: str, params: dict[str, Any]) -> Any:
        url = f"{self.cfg['base_url']}/{method}"
        retries = int(self.cfg["max_retries"])
        last_err: Exception | None = None
        for attempt in range(retries + 1):
            self.limiter.wait(self.sleep)
            try:
                resp = self.http.get(url, params=params)
            except httpx.HTTPError as exc:
                last_err = exc
                log.warning("Codeforces %s network error (attempt %d): %s", method, attempt + 1, exc)
            else:
                body: dict[str, Any] | None
                try:
                    body = resp.json()
                except ValueError:
                    body = None
                if body and body.get("status") == "OK":
                    return body["result"]
                comment = (body or {}).get("comment", "") if body else ""
                if "not found" in comment.lower():
                    raise HandleNotFoundError(str(params.get("handle") or params.get("handles")))
                if resp.status_code == 400 and comment and "limit" not in comment.lower():
                    raise CodeforcesError(comment)
                last_err = CodeforcesError(f"HTTP {resp.status_code}: {comment or resp.text[:200]}")
                log.warning("Codeforces %s failed (attempt %d): %s", method, attempt + 1, last_err)
            if attempt < retries:
                self.sleep(self.cfg["backoff_base_seconds"] * (2**attempt))
        raise CodeforcesUnavailableError(str(last_err))

    # ------------------------------------------------------------------ cached access
    def get(self, method: str, params: dict[str, Any], ttl: timedelta, force: bool = False) -> CfResult:
        key = method + "?" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))
        row = self.db.get(ApiCache, key)
        now = utcnow()
        if row and not force and now - row.fetched_at < ttl:
            return CfResult(json.loads(row.payload), False, row.fetched_at)
        try:
            data = self._request(method, params)
        except HandleNotFoundError:
            raise
        except CodeforcesError as exc:
            if row:
                log.warning("Serving stale cache for %s: %s", key, exc)
                return CfResult(json.loads(row.payload), True, row.fetched_at)
            raise CodeforcesUnavailableError(str(exc)) from exc
        payload = json.dumps(data)
        if row:
            row.payload, row.fetched_at = payload, now
        else:
            self.db.add(ApiCache(key=key, payload=payload, fetched_at=now))
        self.db.commit()
        return CfResult(data, False, now)

    def _user_ttl(self) -> timedelta:
        return timedelta(minutes=self.cache_cfg["user_minutes"])

    def _problemset_ttl(self) -> timedelta:
        return timedelta(hours=self.cache_cfg["problemset_hours"])

    def user_info(self, handle: str, force: bool = False) -> CfResult:
        return self.get("user.info", {"handles": handle}, self._user_ttl(), force)

    def user_rating(self, handle: str, force: bool = False) -> CfResult:
        return self.get("user.rating", {"handle": handle}, self._user_ttl(), force)

    def user_status(self, handle: str, force: bool = False) -> CfResult:
        return self.get("user.status", {"handle": handle}, self._user_ttl(), force)

    def problemset(self) -> CfResult:
        return self.get("problemset.problems", {}, self._problemset_ttl())

    def contests(self) -> CfResult:
        return self.get("contest.list", {"gym": "false"}, self._problemset_ttl())


# ---------------------------------------------------------------------- helpers
def cf_problem_id(problem: dict[str, Any]) -> str:
    return f"{problem.get('contestId', '')}{problem.get('index', '')}"


def cf_problem_url(contest_id: int | None, index: str) -> str:
    if contest_id is None:
        return "https://codeforces.com/problemset"
    if contest_id >= 100000:
        return f"https://codeforces.com/gym/{contest_id}/problem/{index}"
    return f"https://codeforces.com/problemset/problem/{contest_id}/{index}"


def problems_from_problemset(
    problemset: dict[str, Any], contest_starts: dict[int, int] | None = None
) -> list[Problem]:
    stats = {cf_problem_id(s): s.get("solvedCount") for s in problemset.get("problemStatistics", [])}
    starts = contest_starts or {}
    out: list[Problem] = []
    for p in problemset.get("problems", []):
        pid = cf_problem_id(p)
        cid = p.get("contestId")
        out.append(
            Problem(
                source="codeforces",
                id=pid,
                title=p.get("name", pid),
                url=cf_problem_url(cid, p.get("index", "")),
                rating=p.get("rating"),
                rating_is_estimate=False,
                tags=list(p.get("tags", [])),
                contest_id=cid,
                contest_start=starts.get(cid) if cid is not None else None,
                solvers=stats.get(pid),
            )
        )
    return out


def contest_start_map(contests: list[dict[str, Any]]) -> dict[int, int]:
    return {c["id"]: c["startTimeSeconds"] for c in contests if "startTimeSeconds" in c}


def solved_ids_from_submissions(submissions: list[dict[str, Any]]) -> set[str]:
    return {cf_problem_id(s["problem"]) for s in submissions if s.get("verdict") == "OK"}


class CodeforcesSource(ProblemSource):
    name = "codeforces"

    def __init__(self, client: CodeforcesClient) -> None:
        self.client = client
        self.stale = False
        self._problems: list[Problem] | None = None

    def problems(self) -> list[Problem]:
        if self._problems is None:
            ps = self.client.problemset()
            self.stale |= ps.stale
            try:
                contests = self.client.contests()
                self.stale |= contests.stale
                starts = contest_start_map(contests.data)
            except CodeforcesError as exc:  # contest dates are a nice-to-have
                log.warning("contest.list unavailable: %s", exc)
                starts = {}
            self._problems = _memo_problems(ps.fetched_at, ps.data, starts)
        return self._problems

    def solved_ids(self, handle: str) -> set[str]:
        res = self.client.user_status(handle)
        self.stale |= res.stale
        return solved_ids_from_submissions(res.data)


_memo: dict[str, Any] = {}


def _memo_problems(fetched_at: datetime, data: dict[str, Any], starts: dict[int, int]) -> list[Problem]:
    stamp = (fetched_at, len(starts))
    if _memo.get("stamp") != stamp:
        _memo["stamp"] = stamp
        _memo["problems"] = problems_from_problemset(data, starts)
    return _memo["problems"]
