"""End-to-end API tests with a mocked Codeforces (no network)."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Iterator

import httpx
import pytest
from fastapi.testclient import TestClient

from app import db as dbmod
from app.main import app, coach
from app.service import Coach
from app.sources.codeforces import CodeforcesClient
from app.sources.cses import CsesStore, parse_problemset

from .conftest import FIXTURES

NOW = int(time.time())


class FakeCF:
    def __init__(self) -> None:
        self.down = False
        self.calls = 0
        self.extra_contests: list[dict[str, Any]] = []
        tags = ["dp", "greedy", "math", "graphs", "implementation"]
        self.problems = [
            {"contestId": 1900 + i, "index": "A", "name": f"Problem {i}", "rating": 800 + 100 * (i % 8), "tags": [tags[i % 5]]}
            for i in range(80)
        ]
        self.subs = [
            {"problem": self.problems[i], "verdict": "OK" if i % 3 else "WRONG_ANSWER", "creationTimeSeconds": NOW - 86400 * i,
             "author": {"participantType": "CONTESTANT" if i % 4 == 0 else "PRACTICE"}}
            for i in range(0, 30, 2)
        ]

    def __call__(self, req: httpx.Request) -> httpx.Response:
        self.calls += 1
        if self.down:
            return httpx.Response(503, text="down")
        method = req.url.path.rsplit("/", 1)[-1]
        handle = req.url.params.get("handle") or req.url.params.get("handles")
        if handle and handle.lower() not in {"alice", "newbie"}:
            return httpx.Response(400, json={"status": "FAILED", "comment": f"handle: User with handle {handle} not found"})
        newbie = handle and handle.lower() == "newbie"
        result: Any
        if method == "user.info":
            result = [{"handle": handle, **({} if newbie else {"rating": 1200, "maxRating": 1300, "rank": "pupil", "maxRank": "pupil"})}]
        elif method == "user.rating":
            result = [] if newbie else [{"contestId": 1900, "contestName": "Round 1", "rank": 100, "oldRating": 0, "newRating": 1200, "ratingUpdateTimeSeconds": NOW - 86400}]
        elif method == "user.status":
            result = [] if newbie else self.subs
        elif method == "problemset.problems":
            result = {"problems": self.problems, "problemStatistics": [{"contestId": p["contestId"], "index": "A", "solvedCount": 1000 - i} for i, p in enumerate(self.problems)]}
        elif method == "contest.list":
            result = self.extra_contests + [{"id": p["contestId"], "name": f"Round {p['contestId']}", "phase": "FINISHED", "startTimeSeconds": NOW - 86400 * 30, "durationSeconds": 7200} for p in self.problems]
        else:
            return httpx.Response(404)
        return httpx.Response(200, json={"status": "OK", "result": result})


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, FakeCF]]:
    monkeypatch.setenv("CP_COACH_DB_URL", f"sqlite:///{tmp_path / 'test.db'}")
    fake = FakeCF()
    http = httpx.Client(transport=httpx.MockTransport(fake))
    store = CsesStore(data_dir=tmp_path)
    from datetime import datetime
    store.save(parse_problemset((FIXTURES / "cses_problemset.html").read_text()), datetime.utcnow())

    def _coach() -> Iterator[Coach]:
        session = dbmod.new_session()
        try:
            yield Coach(session, CodeforcesClient(session, http=http, sleep=lambda _s: None), store)
        finally:
            session.close()

    app.dependency_overrides[coach] = _coach
    from app.sources import codeforces as cfmod
    cfmod._memo.clear()
    with TestClient(app) as client:
        dbmod.init_engine(f"sqlite:///{tmp_path / 'test.db'}")
        yield client, fake
    app.dependency_overrides.clear()


def test_profile_and_invalid_handle(env: tuple[TestClient, FakeCF]) -> None:
    client, _ = env
    r = client.get("/api/profile/alice")
    assert r.status_code == 200
    body = r.json()
    assert body["rating"] == 1200 and body["total_solved_cf"] == 10 and not body["meta"]["stale"]
    r = client.get("/api/profile/nobody")
    assert r.status_code == 404 and r.json()["code"] == "handle_not_found"


def test_stale_cache_when_codeforces_down(env: tuple[TestClient, FakeCF]) -> None:
    client, fake = env
    assert client.get("/api/analysis/alice").status_code == 200
    fake.down = True
    r = client.post("/api/progress/alice/refresh")
    assert r.status_code == 503
    r = client.get("/api/analysis/alice")  # cache still fresh -> fine
    assert r.status_code == 200
    # Force-expire user cache: refresh failed, data served stale
    from app.db import ApiCache
    from datetime import datetime, timedelta
    s = dbmod.new_session()
    for row in s.query(ApiCache).all():
        row.fetched_at = datetime.utcnow() - timedelta(days=3)
    s.commit()
    r = client.get("/api/analysis/alice")
    assert r.status_code == 200 and r.json()["meta"]["stale"] is True
    assert "cached data" in r.json()["meta"]["stale_message"]
    # a handle never cached -> 503
    assert client.get("/api/analysis/newbie").status_code == 503


def test_recommendations_skip_and_no_repeat(env: tuple[TestClient, FakeCF]) -> None:
    client, _ = env
    r = client.get("/api/recommendations/alice").json()
    daily = r["daily"]
    assert len(daily) == 5
    assert [d["problem"]["source"] for d in daily] == ["cses", "cses", "codeforces", "codeforces", "codeforces"]
    assert client.get("/api/recommendations/alice").json()["daily"] == daily  # stable within a day
    victim = daily[2]["problem"]
    assert client.post("/api/progress/alice/skip", json={"source": "codeforces", "problemId": victim["id"]}).status_code == 200
    after = client.get("/api/recommendations/alice").json()["daily"]
    assert victim["id"] not in {d["problem"]["id"] for d in after}
    assert [d["problem"]["id"] for i, d in enumerate(after) if i != 2] == [d["problem"]["id"] for i, d in enumerate(daily) if i != 2]
    assert r["upsolve"] and all(u["problem"]["source"] == "codeforces" for u in r["upsolve"])


def test_cses_mark_and_list(env: tuple[TestClient, FakeCF]) -> None:
    client, _ = env
    assert client.post("/api/progress/alice/cses", json={"problemId": "1068", "solved": True}).status_code == 200
    lst = client.get("/api/cses", params={"handle": "alice"}).json()
    intro = next(s for s in lst["sections"] if s["name"] == "Introductory Problems")
    assert intro["solved"] == 1 and intro["total"] == 24
    assert client.post("/api/progress/alice/cses", json={"problemId": "1068", "solved": False}).status_code == 200
    assert client.post("/api/progress/alice/cses", json={"problemId": "999999", "solved": True}).status_code == 404
    client.get("/api/analysis/alice")  # analysis stores the daily W_t snapshot
    prog = client.get("/api/progress/alice").json()
    assert len(prog["solved_per_week"]) == 26 and prog["snapshots"]


def test_beginner_recommendations(env: tuple[TestClient, FakeCF]) -> None:
    client, _ = env
    r = client.get("/api/recommendations/newbie").json()
    assert r["beginner_mode"] is True
    assert [d["problem"]["section"] for d in r["daily"][:2]] == ["Introductory Problems", "Sorting and Searching"]
    assert all(800 <= d["problem"]["rating"] <= 1000 for d in r["daily"][2:])


def test_ladder_and_heatmap(env: tuple[TestClient, FakeCF]) -> None:
    client, _ = env
    r = client.get("/api/ladder/alice").json()
    assert r["selected_rating"] == 1200 and r["suggested"] == [1200, 1300, 1400]
    assert r["problems"] and all(p["rating"] == 1200 for p in r["problems"])
    assert any(rung["solved"] for rung in r["rungs"])
    r = client.get("/api/ladder/alice", params={"rating": 900, "tag": "dp"}).json()
    assert all(p["rating"] == 900 and "dp" in p["tags"] for p in r["problems"])
    assert client.get("/api/ladder/alice", params={"rating": 950}).status_code == 422
    prog = client.get("/api/progress/alice").json()
    assert len(prog["daily_counts"]) == 365 and sum(d["count"] for d in prog["daily_counts"]) > 0


def test_notes_review_hints_report_guides(env: tuple[TestClient, FakeCF]) -> None:
    client, _ = env
    # notes
    assert client.put("/api/notes/alice", json={"source": "cses", "problemId": "1068", "title": "Weird Algorithm", "url": "u", "text": "collatz"}).status_code == 200
    notes = client.get("/api/notes/alice").json()["notes"]
    assert notes[0]["text"] == "collatz"
    client.put("/api/notes/alice", json={"source": "cses", "problemId": "1068", "text": ""})
    assert client.get("/api/notes/alice").json()["notes"] == []
    # review deck
    assert client.post("/api/review/alice", json={"source": "cses", "problemId": "1068"}).json()["message"] == "added"
    assert client.post("/api/review/alice", json={"source": "cses", "problemId": "1068"}).json()["message"] == "already in your deck"
    deck = client.get("/api/review/alice").json()
    assert deck["total"] == 1 and deck["due"] == [] and deck["upcoming"][0]["problem_id"] == "1068"
    card = client.post("/api/review/alice/grade", json={"source": "cses", "problemId": "1068", "grade": "good"}).json()
    assert card["interval_days"] == 3 and card["reps"] == 1
    assert client.post("/api/review/alice/grade", json={"source": "cses", "problemId": "1083", "grade": "good"}).status_code == 404
    client.post("/api/review/alice/remove", json={"source": "cses", "problemId": "1068"})
    assert client.get("/api/review/alice").json()["total"] == 0
    # hints
    h = client.get("/api/hints/codeforces/1900A", params={"handle": "alice"}).json()
    assert len(h["hints"]) == 3 and h["expected_minutes"] and "google" in h["solution_url"]
    assert client.get("/api/hints/cses/999999").status_code == 404
    # weekly report
    rep = client.get("/api/report/alice").json()
    assert len(rep["daily"]) == 7 and rep["solved_total"] >= 1
    assert client.get("/api/report/alice", params={"weeks_ago": 1}).json()["weeks_ago"] == 1
    # guides
    assert len(client.get("/api/guides").json()["guides"]) >= 20


def test_contests_goal_reminders(env: tuple[TestClient, FakeCF]) -> None:
    client, fake = env
    future = int(time.time()) + 3 * 86400
    fake.extra_contests = [{"id": 9001, "name": "Codeforces Round 2000 (Div. 2)", "phase": "BEFORE", "startTimeSeconds": future, "durationSeconds": 7200},
                           {"id": 9002, "name": "Kotlin Heroes: Episode 16", "phase": "BEFORE", "startTimeSeconds": future + 86400, "durationSeconds": 9000}]
    r = client.get("/api/contests/alice").json()
    assert [c["id"] for c in r["upcoming"]] == [9001, 9002]
    assert r["upcoming"][0]["rated_for_you"] and not r["upcoming"][1]["rated_for_you"]
    assert r["target"] == 1400 and r["target_is_default"] and r["plan"]["milestones"][0]["contest_id"] == 9001
    assert client.put("/api/goal/alice", json={"target": 1600}).status_code == 200
    assert client.post("/api/reminders/alice", json={"contestId": 9001, "minutesBefore": 30}).status_code == 200
    r = client.get("/api/contests/alice").json()
    assert r["target"] == 1600 and not r["target_is_default"] and r["upcoming"][0]["reminder_minutes"] == 30
    client.post("/api/reminders/alice", json={"contestId": 9001, "minutesBefore": None})
    assert client.get("/api/contests/alice").json()["upcoming"][0]["reminder_minutes"] is None
    ics = client.get("/api/contest-ics/9001", params={"minutes": 15})
    assert ics.status_code == 200 and "TRIGGER:-PT15M" in ics.text and ics.headers["content-type"].startswith("text/calendar")
