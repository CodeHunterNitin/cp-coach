// Typed client for the CP Coach backend. Types mirror backend/app/schemas.py.
import { useCallback, useEffect, useState } from "react";

export type Source = "codeforces" | "cses";
export type Classification = "weak" | "developing" | "strong";

export interface Meta { stale: boolean; stale_message: string | null; fetched_at: string | null }

export interface Problem {
  source: Source; id: string; title: string; url: string;
  rating: number | null; rating_is_estimate: boolean; tags: string[]; solved_by_me: boolean;
  contest_id: number | null; contest_start: number | null; section: string | null;
  solvers: number | null; attempts: number | null;
}

export interface ContestPoint { contest_id: number; contest_name: string; rank: number; old_rating: number; new_rating: number; time: number }
export interface Profile {
  meta: Meta; handle: string; rating: number | null; max_rating: number | null; rank: string | null; max_rank: string | null;
  avatar: string | null; contests: ContestPoint[]; total_submissions: number; total_solved_cf: number; total_solved_cses: number;
  solved_by_rating: { rating: number; count: number }[];
}

export interface TagStat {
  tag: string; solved: number; solved_cf: number; solved_cses: number; submissions: number; fail_rate: number;
  avg_rating: number | null; days_since_last: number | null; share_at_level: number; my_share: number; expected_solved: number;
  g: number; f: number; h: number; d: number; weakness: number; strength: number; classification: Classification;
}
export interface Analysis {
  meta: Meta; handle: string; rating_used: number; unrated: boolean; total_solved: number;
  tags: TagStat[]; weak: string[]; developing: string[]; strong: string[];
}

export interface Recommendation {
  problem: Problem; kind: "cses" | "cf" | "stretch" | "learn" | "apply" | "upsolve"; score: number; reason: string;
  tag: string | null; resource_url: string | null; resource_name: string | null;
}
export interface TopicPath {
  tag: string; weakness: number; classification: Classification; resource_url: string | null; resource_name: string | null;
  learn: Recommendation[]; learn_solved: number; apply_unlocked: boolean; apply: Recommendation[];
}
export interface UpsolveItem { problem: Problem; contest_name: string | null; last_attempt: number; attempts: number }
export interface Recommendations {
  meta: Meta; handle: string; rating_used: number; beginner_mode: boolean;
  daily: Recommendation[]; topic_paths: TopicPath[]; upsolve: UpsolveItem[];
}
export interface Topic { meta: Meta; handle: string; stat: TagStat | null; path: TopicPath }
export interface CsesSection { name: string; solved: number; total: number; problems: Problem[] }
export interface CsesList { fetched_at: string | null; sections: CsesSection[] }
export interface Progress {
  meta: Meta; handle: string; current_streak: number; longest_streak: number;
  solved_per_week: { week_start: string; codeforces: number; cses: number }[];
  snapshots: { day: string; weakness: Record<string, number> }[];
  daily_counts: { day: string; count: number }[];
  total_active_days: number;
}
export interface Ladder {
  meta: Meta; handle: string; rating_used: number; selected_rating: number; tag: string | null;
  suggested: number[]; rungs: { rating: number; solved: number; total: number }[]; problems: Problem[]; tags: string[];
}

export interface Hints { source: Source; id: string; title: string; hints: string[]; expected_minutes: number | null; solution_url: string; note: string }
export interface Note { source: Source; problem_id: string; title: string; url: string; text: string; updated_at: string }
export type Grade = "again" | "hard" | "good" | "easy";
export interface ReviewCard {
  source: Source; problem_id: string; title: string; url: string; rating: number | null; tags: string[];
  ease: number; interval_days: number; reps: number; lapses: number; due: string; last_reviewed: string | null;
}
export interface Review { due: ReviewCard[]; upcoming: ReviewCard[]; total: number; reviewed_today: number }
export interface UpcomingContest {
  id: number; name: string; start: number; duration: number; kind: string; rated_for_you: boolean;
  reminder_minutes: number | null; url: string; calendar_url: string;
}
export interface RatingPlan {
  target: number; gap: number; avg_gain: number; contests_needed: number; practice_band: number[];
  weekly_targets: { label: string; count: number }[];
  milestones: { contest_id: number; name: string; start: number; projected_rating: number }[];
  checklist: string[];
}
export interface Contests { meta: Meta; handle: string; rating: number; target: number; target_is_default: boolean; plan: RatingPlan; upcoming: UpcomingContest[] }
export interface WeeklyReport {
  meta: Meta; handle: string; weeks_ago: number; week_start: string; week_end: string;
  solved_cf: number; solved_cses: number; solved_total: number; prev_total: number; submissions: number;
  accept_rate: number | null; active_days: number; daily: { day: string; count: number }[];
  by_tag: { tag: string; count: number }[]; by_band: Record<"below" | "at" | "above", number>; avg_rating: number | null;
  hardest: { source: Source; id: string; title: string; url: string; rating: number | null } | null;
  contests: { name: string; rank: number; delta: number; new_rating: number }[]; rating_change: number;
  improved: { tag: string; before: number; after: number }[]; worsened: { tag: string; before: number; after: number }[];
  highlights: string[]; next_focus: string[]; target_next_week: number;
}
export interface Guide { tag: string; title: string; summary: string; recognise: string[]; key_ideas: string[]; pitfalls: string[]; resources: string[][] }

export class ApiError extends Error {
  constructor(public status: number, message: string, public code?: string) { super(message); }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...init });
  } catch {
    throw new ApiError(0, "Can't reach the CP Coach backend. Is it running on port 8000?");
  }
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, body.detail ?? `Request failed (${res.status})`, body.code);
  return body as T;
}

const h = (handle: string) => encodeURIComponent(handle);

// Small GET cache so switching pages is instant and concurrent requests for the same URL are shared.
const cache = new Map<string, { at: number; p: Promise<unknown> }>();
const TTL = 60_000;
function get<T>(path: string): Promise<T> {
  const hit = cache.get(path);
  if (hit && Date.now() - hit.at < TTL) return hit.p as Promise<T>;
  const p = request<T>(path).catch((e) => { cache.delete(path); throw e; });
  cache.set(path, { at: Date.now(), p });
  return p;
}
export function invalidate() { cache.clear(); }
function mutate<T>(path: string, init: RequestInit): Promise<T> {
  return request<T>(path, init).finally(invalidate);
}

export const api = {
  profile: (handle: string) => get<Profile>(`/api/profile/${h(handle)}`),
  analysis: (handle: string) => get<Analysis>(`/api/analysis/${h(handle)}`),
  recommendations: (handle: string) => get<Recommendations>(`/api/recommendations/${h(handle)}`),
  topic: (handle: string, tag: string) => get<Topic>(`/api/topics/${h(handle)}/${encodeURIComponent(tag)}`),
  ladder: (handle: string, rating?: number, tag?: string) => {
    const q = new URLSearchParams();
    if (rating) q.set("rating", String(rating));
    if (tag) q.set("tag", tag);
    return get<Ladder>(`/api/ladder/${h(handle)}?${q}`);
  },
  progress: (handle: string) => get<Progress>(`/api/progress/${h(handle)}`),
  cses: (handle: string) => get<CsesList>(`/api/cses?handle=${h(handle)}`),
  refresh: (handle: string) => mutate<{ ok: boolean; submissions: number }>(`/api/progress/${h(handle)}/refresh`, { method: "POST" }),
  markCses: (handle: string, problemId: string, solved: boolean) =>
    mutate(`/api/progress/${h(handle)}/cses`, { method: "POST", body: JSON.stringify({ problemId, solved }) }),
  skip: (handle: string, source: Source, problemId: string) =>
    mutate(`/api/progress/${h(handle)}/skip`, { method: "POST", body: JSON.stringify({ source, problemId }) }),
  importCses: (handle: string, csesUserId: string) =>
    mutate<{ readable: boolean; imported: number; message: string }>(`/api/progress/${h(handle)}/cses/import`, {
      method: "POST", body: JSON.stringify({ csesUserId }),
    }),
  refreshCses: () => mutate<{ message: string; problems: number }>(`/api/cses/refresh`, { method: "POST" }),
  hints: (source: Source, id: string, handle?: string) =>
    get<Hints>(`/api/hints/${source}/${encodeURIComponent(id)}${handle ? `?handle=${h(handle)}` : ""}`),
  notes: (handle: string) => get<{ notes: Note[] }>(`/api/notes/${h(handle)}`),
  saveNote: (handle: string, n: { source: Source; problemId: string; title: string; url: string; text: string }) =>
    mutate<{ ok: boolean; message: string }>(`/api/notes/${h(handle)}`, { method: "PUT", body: JSON.stringify(n) }),
  review: (handle: string) => get<Review>(`/api/review/${h(handle)}`),
  addReview: (handle: string, source: Source, problemId: string) =>
    mutate<{ ok: boolean; message: string }>(`/api/review/${h(handle)}`, { method: "POST", body: JSON.stringify({ source, problemId }) }),
  gradeReview: (handle: string, source: Source, problemId: string, grade: Grade) =>
    mutate<ReviewCard>(`/api/review/${h(handle)}/grade`, { method: "POST", body: JSON.stringify({ source, problemId, grade }) }),
  removeReview: (handle: string, source: Source, problemId: string) =>
    mutate(`/api/review/${h(handle)}/remove`, { method: "POST", body: JSON.stringify({ source, problemId }) }),
  report: (handle: string, weeksAgo = 0) => get<WeeklyReport>(`/api/report/${h(handle)}?weeks_ago=${weeksAgo}`),
  contests: (handle: string) => get<Contests>(`/api/contests/${h(handle)}`),
  setGoal: (handle: string, target: number) => mutate(`/api/goal/${h(handle)}`, { method: "PUT", body: JSON.stringify({ target }) }),
  setReminder: (handle: string, contestId: number, minutesBefore: number | null) =>
    mutate(`/api/reminders/${h(handle)}`, { method: "POST", body: JSON.stringify({ contestId, minutesBefore }) }),
  icsUrl: (contestId: number, minutes: number) => `/api/contest-ics/${contestId}?minutes=${minutes}`,
  guides: () => get<{ guides: Guide[] }>(`/api/guides`),
};

export function useApi<T>(fn: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const load = useCallback(fn, deps);
  const reload = useCallback(
    (quiet = false) => {
      if (!quiet) setLoading(true);
      setError(null);
      return load()
        .then(setData)
        .catch((e: unknown) => setError(e instanceof ApiError ? e : new ApiError(0, String(e))))
        .finally(() => setLoading(false));
    },
    [load],
  );
  useEffect(() => { void reload(); }, [reload]);
  return { data, error, loading, reload, setData };
}
