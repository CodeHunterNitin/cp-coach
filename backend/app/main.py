"""CP Coach FastAPI app."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator, Iterator

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from .config import FRONTEND_DIST
from .db import get_session, init_engine
from .schemas import (
    AnalysisResponse,
    CsesImportRequest,
    CsesImportResponse,
    CsesListResponse,
    CsesMarkRequest,
    CsesRefreshResponse,
    LadderResponse,
    OkResponse,
    ProfileResponse,
    ProgressResponse,
    RecommendationsResponse,
    RefreshResponse,
    SkipRequest,
    TopicResponse,
)
from .features import Features, guides as all_guides
from .schemas import (
    ContestsResponse,
    GoalIn,
    GuidesResponse,
    HintResponse,
    NoteIn,
    NotesResponse,
    ReminderIn,
    ReviewCardOut,
    ReviewGradeIn,
    ReviewIn,
    ReviewResponse,
    WeeklyReport,
)
from .service import Coach
from .sources.codeforces import CodeforcesError, CodeforcesUnavailableError, HandleNotFoundError
from .sources.cses import CsesLayoutError, CsesRefreshTooSoon, CsesStore, fetch_user_stats

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("cp_coach")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    engine = init_engine()
    log.info("Database: %s", engine.url.render_as_string(hide_password=True))
    store = CsesStore()
    if store.load() is None:
        try:
            store.refresh(force=True)
            log.info("Fetched CSES problem list for the first time")
        except Exception as exc:  # noqa: BLE001
            log.warning("Could not fetch CSES list at startup: %s", exc)
    yield


app = FastAPI(title="CP Coach", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HandleNotFoundError)
async def _not_found(_: Request, exc: HandleNotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc), "code": "handle_not_found"})


@app.exception_handler(CodeforcesUnavailableError)
async def _cf_down(_: Request, exc: CodeforcesUnavailableError) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={"detail": "Codeforces is unreachable and there is no cached data for this handle yet. Try again in a few minutes.", "code": "codeforces_unavailable"},
    )


@app.exception_handler(CodeforcesError)
async def _cf_error(_: Request, exc: CodeforcesError) -> JSONResponse:
    return JSONResponse(status_code=502, content={"detail": str(exc), "code": "codeforces_error"})


def coach(db: Session = Depends(get_session)) -> Iterator[Coach]:
    yield Coach(db)


@app.get("/api/health")
def health() -> OkResponse:
    return OkResponse()


@app.get("/api/profile/{handle}", response_model=ProfileResponse)
def profile(handle: str, c: Coach = Depends(coach)) -> ProfileResponse:
    return c.profile(handle)


@app.get("/api/analysis/{handle}", response_model=AnalysisResponse)
def analysis(handle: str, c: Coach = Depends(coach)) -> AnalysisResponse:
    return c.analysis(handle)


@app.get("/api/recommendations/{handle}", response_model=RecommendationsResponse)
def recommendations(handle: str, c: Coach = Depends(coach)) -> RecommendationsResponse:
    res = c.recommendations(handle)
    f = Features(c)
    for r in res.daily:  # solved daily problems join the spaced-repetition deck automatically
        if r.problem.solved_by_me:
            f.add_card(res.handle, r.problem)
    return res


@app.get("/api/topics/{handle}/{tag}", response_model=TopicResponse)
def topic(handle: str, tag: str, c: Coach = Depends(coach)) -> TopicResponse:
    return c.topic(handle, tag)


@app.get("/api/ladder/{handle}", response_model=LadderResponse)
def ladder(handle: str, rating: int | None = None, tag: str | None = None, c: Coach = Depends(coach)) -> LadderResponse:
    if rating is not None and (rating < 800 or rating > 3500 or rating % 100):
        raise HTTPException(422, "rating must be a multiple of 100 between 800 and 3500")
    return c.ladder(handle, rating, tag or None)


@app.get("/api/progress/{handle}", response_model=ProgressResponse)
def progress(handle: str, c: Coach = Depends(coach)) -> ProgressResponse:
    return c.progress(handle)


@app.post("/api/progress/{handle}/refresh", response_model=RefreshResponse)
def refresh(handle: str, c: Coach = Depends(coach)) -> RefreshResponse:
    user = c.user(handle, force=True)
    if user.stale:
        raise HTTPException(503, "Codeforces is unreachable right now; your cached data was kept.")
    return RefreshResponse(ok=True, submissions=len(user.submissions), fetched_at=user.fetched_at)


@app.post("/api/progress/{handle}/cses", response_model=OkResponse)
def mark_cses(handle: str, body: CsesMarkRequest, c: Coach = Depends(coach)) -> OkResponse:
    if body.problemId not in {p.id for p in c.cses_source.problems()}:
        raise HTTPException(404, f"Unknown CSES problem {body.problemId}")
    c.cses_source.set_solved(handle, body.problemId, body.solved)
    return OkResponse(message="marked solved" if body.solved else "unmarked")


@app.post("/api/progress/{handle}/cses/import", response_model=CsesImportResponse)
def import_cses(handle: str, body: CsesImportRequest, c: Coach = Depends(coach)) -> CsesImportResponse:
    result = fetch_user_stats(body.csesUserId.strip())
    if not result.readable:
        return CsesImportResponse(readable=False, imported=0, message=result.message)
    known = {p.id for p in c.cses_source.problems()}
    ids = [i for i in result.solved_ids if i in known]
    for pid in ids:
        c.cses_source.set_solved(handle, pid, True, origin="import")
    return CsesImportResponse(readable=True, imported=len(ids), message=result.message)


@app.post("/api/progress/{handle}/skip", response_model=OkResponse)
def skip(handle: str, body: SkipRequest, c: Coach = Depends(coach)) -> OkResponse:
    c.skip(handle, body.source, body.problemId)
    return OkResponse(message="skipped")


@app.get("/api/cses", response_model=CsesListResponse)
def cses_list(handle: str | None = None, c: Coach = Depends(coach)) -> CsesListResponse:
    return c.cses_list(handle)


@app.post("/api/cses/refresh", response_model=CsesRefreshResponse)
def cses_refresh() -> CsesRefreshResponse:
    store = CsesStore()
    try:
        data = store.refresh()
    except CsesRefreshTooSoon as exc:
        raise HTTPException(429, str(exc)) from exc
    except CsesLayoutError as exc:
        raise HTTPException(502, f"CSES page layout changed and no saved list exists: {exc}") from exc
    except Exception as exc:  # noqa: BLE001 - network
        raise HTTPException(503, f"Could not reach CSES: {exc}") from exc
    return CsesRefreshResponse(ok=True, problems=len(data["problems"]), fetched_at=data["fetched_at"], message="CSES list refreshed")


# ---------------------------------------------------------------------- hints, notes, review, report, contests, guides
@app.get("/api/hints/{source}/{problem_id}", response_model=HintResponse)
def hints(source: str, problem_id: str, handle: str | None = None, c: Coach = Depends(coach)) -> HintResponse:
    if source not in ("codeforces", "cses"):
        raise HTTPException(404, "Unknown source")
    return Features(c).hints(source, problem_id, handle)


@app.get("/api/notes/{handle}", response_model=NotesResponse)
def notes(handle: str, c: Coach = Depends(coach)) -> NotesResponse:
    return Features(c).notes(handle)


@app.put("/api/notes/{handle}", response_model=OkResponse)
def save_note(handle: str, body: NoteIn, c: Coach = Depends(coach)) -> OkResponse:
    if len(body.text) > 20000:
        raise HTTPException(413, "Notes are limited to 20,000 characters")
    Features(c).save_note(handle, body.source, body.problemId, body.title, body.url, body.text)
    return OkResponse(message="saved" if body.text.strip() else "deleted")


@app.get("/api/review/{handle}", response_model=ReviewResponse)
def review(handle: str, c: Coach = Depends(coach)) -> ReviewResponse:
    return Features(c).review(handle)


@app.post("/api/review/{handle}", response_model=OkResponse)
def review_add(handle: str, body: ReviewIn, c: Coach = Depends(coach)) -> OkResponse:
    f = Features(c)
    added = f.add_card(handle, f.find_problem(body.source, body.problemId))
    return OkResponse(message="added" if added else "already in your deck")


@app.post("/api/review/{handle}/grade", response_model=ReviewCardOut)
def review_grade(handle: str, body: ReviewGradeIn, c: Coach = Depends(coach)) -> ReviewCardOut:
    return Features(c).grade_card(handle, body.source, body.problemId, body.grade)


@app.post("/api/review/{handle}/remove", response_model=OkResponse)
def review_remove(handle: str, body: ReviewIn, c: Coach = Depends(coach)) -> OkResponse:
    Features(c).remove_card(handle, body.source, body.problemId)
    return OkResponse(message="removed")


@app.get("/api/report/{handle}", response_model=WeeklyReport)
def report(handle: str, weeks_ago: int = 0, c: Coach = Depends(coach)) -> WeeklyReport:
    if not 0 <= weeks_ago <= 104:
        raise HTTPException(422, "weeks_ago must be between 0 and 104")
    return Features(c).report(handle, weeks_ago)


@app.get("/api/contests/{handle}", response_model=ContestsResponse)
def contests(handle: str, c: Coach = Depends(coach)) -> ContestsResponse:
    return Features(c).contests(handle)


@app.put("/api/goal/{handle}", response_model=OkResponse)
def set_goal(handle: str, body: GoalIn, c: Coach = Depends(coach)) -> OkResponse:
    Features(c).set_goal(handle, body.target)
    return OkResponse(message="saved")


@app.post("/api/reminders/{handle}", response_model=OkResponse)
def set_reminder(handle: str, body: ReminderIn, c: Coach = Depends(coach)) -> OkResponse:
    if body.minutesBefore is not None and not 1 <= body.minutesBefore <= 10080:
        raise HTTPException(422, "minutesBefore must be between 1 and 10080")
    Features(c).set_reminder(handle, body.contestId, body.minutesBefore)
    return OkResponse(message="saved" if body.minutesBefore is not None else "removed")


@app.get("/api/contest-ics/{contest_id}")
def contest_ics(contest_id: int, minutes: int = 60, c: Coach = Depends(coach)) -> Response:
    name, body = Features(c).contest_ics(contest_id, max(1, min(10080, minutes)))
    return Response(body, media_type="text/calendar", headers={"Content-Disposition": f'attachment; filename="codeforces-{contest_id}.ics"'})


@app.get("/api/guides", response_model=GuidesResponse)
def guides() -> GuidesResponse:
    return all_guides()


# ---------------------------------------------------------------------- built frontend (single-service deploy)
# When frontend/dist exists (after `npm run build`, or inside the Docker image), the API also serves the app,
# so the whole thing runs as one process on one URL.
if (FRONTEND_DIST / "index.html").exists():
    if (FRONTEND_DIST / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(404, "Not found")
        candidate = (FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and FRONTEND_DIST.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
