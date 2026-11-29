# CP Coach

CP Coach analyses a Codeforces profile, finds weak topics, and recommends practice problems from
both the **CSES Problem Set** (to learn the standard technique) and **Codeforces** (to practise it in
contest-style problems). There's no login: you just enter a Codeforces handle.

- **Backend:** Python 3.11, FastAPI, SQLAlchemy + SQLite (cache and progress)
- **Frontend:** React, Vite, TypeScript, Tailwind CSS, Recharts

## Run it locally

### 1. Backend (port 8000)

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

The API docs are at http://localhost:8000/docs. The SQLite database (`backend/cp_coach.db`) is
created on first start.

Run the tests:

```bash
cd backend
pytest -q
```

### 2. Frontend (port 5173)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and enter a handle. Vite proxies `/api` to `http://127.0.0.1:8000`.

### One terminal instead of two

Build the frontend once and the backend serves it too:

```bash
cd frontend && npm install && npm run build && cd ..
cd backend && uvicorn app.main:app --port 8000
```

Then open http://localhost:8000. The backend serves the app whenever `frontend/dist` exists.

### Put it online for free

See **[DEPLOY.md](DEPLOY.md)** for a click-by-click guide covering GitHub, a free Neon
Postgres and the Render free plan. The `Dockerfile` builds the frontend and runs the API in one
container, and `render.yaml` is an optional Render Blueprint.

Set `DATABASE_URL` to any Postgres URL (`postgres://…` or `postgresql://…`) to store data there
instead of SQLite. On free hosts the disk is wiped on every restart, so use Postgres there.

### First load

The first load of a new handle takes about 10 seconds, because Codeforces allows roughly one
request every 2 seconds and the first visit needs `user.info`, `user.rating`, `user.status`,
`problemset.problems` and `contest.list`. After that, everything is served from the cache.

## How it works

### Data sources (`backend/app/sources/`)

Both sources implement the `ProblemSource` interface (`base.py`) and return the common
`Problem` model: `{source, id, title, url, rating, rating_is_estimate, tags, solved_by_me}`,
plus a few optional extras (section, solver counts, contest start time).

**Codeforces** (`codeforces.py`) uses the public API with no key:
- A global rate limiter keeps calls at least 2 s apart. Failed calls are retried with exponential
  backoff (2, 4, 8, 16 s), including "Call limit exceeded".
- Responses are cached in SQLite: `problemset.problems` and `contest.list` for 24 h, user data for
  30 min. If Codeforces is down, the last cached copy is served and every response carries
  `meta.stale = true`, which the UI shows as a banner. If nothing is cached yet, you get a 503.
- An unknown handle returns 404.

**CSES** (`cses.py`) has no API:
- `https://cses.fi/problemset/` is fetched once, parsed, and saved to `data/cses_problems.json`
  (id, title, url, section, solvers, attempts, estimated rating). `POST /api/cses/refresh` refuses
  if the saved copy is less than 7 days old.
- If the page layout changes and fewer than 50 problems parse, the last saved JSON is kept and a
  warning is logged.
- **Estimated rating:** within each section, `percentile` = share of the section's other problems
  with fewer solvers, `D = 1 - percentile`, `R_hat = round_to_100(800 + 1800 * D)`, clipped to
  [800, 2600]. It's labelled "est." everywhere in the UI.
- **Tags:** `data/cses_tag_map.json` maps each section to Codeforces tags.
  `data/cses_problem_tags.json` (problemId -> tags) overrides the section tags and covers the
  "Additional Problems I/II" sections, which have no section mapping. Those overrides are a
  best-effort starting set, so edit them freely. Problems with no tags still appear on the CSES
  page but aren't used in recommendations.
- **Import:** CSES only shows a user's statistics page (`/problemset/user/{id}/`) to logged-in
  users (checked on 26 Nov 2026), so the Import button explains this and you tick problems manually.
  The parser is kept in place in case CSES ever makes that page public.

### Analysis (`backend/app/analysis.py`)

For each Codeforces tag `t`, with `r` = current rating (800 if unrated):

| Symbol | Meaning |
|---|---|
| `s_t` | distinct problems solved with tag t (CF + ticked CSES via mapped tags) |
| `f_t` | non-AC submissions / all judged submissions with tag t (CF) |
| `R_t` | average rating of solved CF problems with tag t |
| `Δ_t` | days since the last solve with tag t (CF + CSES) |
| `p_t` | share of CF problems rated in [800, r + 200] that have tag t |
| `q_t` | `s_t` / total problems solved |

```
g_t = 1 - min(1, q_t / p_t)
h_t = max(0, (r - R_t) / r)        (1 if nothing solved)
d_t = 1 - exp(-Δ_t / 30)           (1 if never solved)
W_t = 0.35 g_t + 0.25 f_t + 0.25 h_t + 0.15 d_t
```

Each term is clipped to [0, 1]. Tags with `p_t < 0.02` and `*special` are ignored. The tag is
**weak** if `W_t >= 0.55`, **developing** if it's 0.35–0.55, and **strong** below that. All weights
and thresholds are in `backend/config.yaml`. Each analysis run stores a daily snapshot of `W_t`
for the Progress page.

### Recommendations (`backend/app/recommender.py`)

- **Bands:** CF `[r - 100, r + 300]`, CSES `[r - 300, r + 300]` (using the estimated rating).
  Very high ratings, where nothing sits in the band, relax the lower edge.
- **Candidates** are problems you haven't solved. Codeforces contests from the last 3 years are
  preferred.
- **Score:** `P = max W_t over the problem's tags`, plus 0.1 in `[r + 100, r + 200]`, minus 0.2
  for a CF problem with more than 3 tags.
- **Daily set of 5:** 2 CSES problems from your weakest tags (most-solved first), 2 CF problems from
  your weakest tags in the band, and 1 CF stretch problem (`r + 200` to `r + 300`) from a
  developing tag. The set is fixed for the day. A shown problem doesn't come back for 14 days
  unless you skipped it, and a skipped problem is replaced in the same slot.
- **0 submissions:** CSES Introductory, then Sorting and Searching, then CF 800–1000.
- **Topic path** for each weak tag (or the 3 weakest developing tags if nothing is weak):
  "Learn" is up to 5 CSES classics. "Apply" is 10 CF problems in the band, easiest first, and
  unlocks when 3 Learn problems are solved.
- **Quality and hygiene:** a small bonus for well-solved (well-tested) problems (`quality_weight`), and April-Fools
  (`*special`) problems and problems already in your upsolve queue are never suggested as fresh practice.
- **Ladders:** for each rating from 800 to 3500, the 40 most-solved Codeforces problems (`ladder_per_rung`),
  optionally filtered by topic. Rungs at your level are starred.
- **Upsolve queue:** CF problems attempted as `CONTESTANT` but never accepted, most recent first.
- Every recommendation has a one-line reason and a CP-Algorithms / USACO Guide link
  (`backend/app/resources.py`).

## Study tools

- **Dark / light theme:** the gear button (sidebar, or top right on phones) switches Light, Dark or System.
- **Hide tags:** a setting that hides topic tags everywhere; each problem gets a "Show tags" button.
- **Expected time:** every rated problem shows a rough solve time, about 20 min at your rating and doubling every
  +250 (`backend/app/extras.py`). Hide it on one problem with the eye icon, or everywhere in Settings.
- **3 hints per problem:** revealed one at a time, from general to specific. Codeforces blocks automated access to
  statements and editorials and CSES has no editorials, so hints are built from the problem's topics and difficulty
  (`TAG_HINTS` in `extras.py`), not its statement.
- **Show solution:** after a spoiler check, opens a search for the official editorial (Codeforces) or
  community solutions on USACO Guide (CSES).
- **Notes:** a note per problem, plus a Notes page to search and edit them all.
- **Spaced repetition:** solved daily problems join a review deck automatically ("Review later" adds any problem).
  Re-solve each card when it's due and grade it Again / Hard / Good / Easy (SM-2 style, `srs.py`).
- **Topic guides:** a one-page primer for 25 techniques (how to spot it, key ideas, pitfalls, links), also shown on
  each Topics page (`guides.py`).
- **Weekly report:** Monday–Sunday totals, acceptance, daily chart, topics, difficulty mix, contests, weakness changes,
  highlights and a target for next week. Browse earlier weeks (`report.py`).
- **Contests & rating plan:** pick a target rating (default: next rank). The plan estimates contests needed from your
  recent average gain, projects your rating across upcoming rated rounds, and lists weekly targets and a contest
  checklist (`plan.py`). Upcoming Codeforces rounds are marked rated or unrated for you.
- **Contest reminders:** choose 15 min to 1 day before. While CP Coach is open in the browser you get a notification;
  for a reminder that always fires, use "Google" (Google Calendar) or ".ics" (Apple Calendar / Outlook, with an alarm).

## API

| Method | Path | |
|---|---|---|
| GET | `/api/profile/{handle}` | rating, rank, contest graph, totals, solved by rating |
| GET | `/api/analysis/{handle}` | per-tag stats, W_t, classification |
| GET | `/api/recommendations/{handle}` | daily set, topic paths, upsolve queue |
| GET | `/api/topics/{handle}/{tag}` | one tag's stats + Learn/Apply path |
| GET | `/api/ladder/{handle}?rating=&tag=` | Codeforces ladder: the most-solved problems per rating rung, with your progress |
| GET | `/api/progress/{handle}` | streaks, solved per week, daily heatmap, W_t snapshots |
| GET | `/api/cses?handle=` | CSES list grouped by section with solved flags |
| POST | `/api/progress/{handle}/refresh` | re-sync Codeforces submissions (bypasses cache) |
| POST | `/api/progress/{handle}/cses` | `{problemId, solved}` mark/unmark a CSES problem |
| POST | `/api/progress/{handle}/cses/import` | `{csesUserId}` try importing CSES stats |
| POST | `/api/progress/{handle}/skip` | `{source, problemId}` skip a problem |
| POST | `/api/cses/refresh` | re-fetch the CSES list (429 if fetched < 7 days ago) |
| GET | `/api/hints/{source}/{problemId}?handle=` | 3 hints, expected minutes, solution link |
| GET / PUT | `/api/notes/{handle}` | list notes / `{source, problemId, title, url, text}` save (empty text deletes) |
| GET | `/api/review/{handle}` | due and upcoming review cards |
| POST | `/api/review/{handle}` | `{source, problemId}` add to the deck |
| POST | `/api/review/{handle}/grade` | `{source, problemId, grade}` grade = again, hard, good or easy |
| POST | `/api/review/{handle}/remove` | `{source, problemId}` remove from the deck |
| GET | `/api/report/{handle}?weeks_ago=0` | weekly report |
| GET | `/api/contests/{handle}` | upcoming contests, reminders, rating plan |
| PUT | `/api/goal/{handle}` | `{target}` rating goal (800–4000) |
| POST | `/api/reminders/{handle}` | `{contestId, minutesBefore}` (null removes) |
| GET | `/api/contest-ics/{contestId}?minutes=60` | calendar file with an alarm |
| GET | `/api/guides` | all topic guides |

Every response is a pydantic model (`backend/app/schemas.py`).

## Layout

```
backend/
  app/
    main.py          FastAPI routes + error handlers
    service.py       glue: loads data, runs analysis/recommender, persists daily sets
    analysis.py      weakness scores (pure functions)
    recommender.py   daily set, topic paths, upsolve (pure functions)
    resources.py     tag -> learning resource
    schemas.py       pydantic models
    db.py            SQLAlchemy tables
    config.py        loads config.yaml
    sources/         base.py (ProblemSource, Problem), codeforces.py, cses.py
  data/              cses_problems.json, cses_tag_map.json, cses_problem_tags.json
  tests/             analysis, recommender, CSES parser (saved HTML fixture), API (mocked CF)
  config.yaml
frontend/
  src/api.ts         typed API client
  src/pages/         Home, Dashboard, Practice, Ladder, Topics, Cses, Upsolve, Progress
```
