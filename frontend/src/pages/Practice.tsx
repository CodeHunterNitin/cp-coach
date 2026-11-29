import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Info, Lock, Unlock } from "lucide-react";
import { api, useApi } from "../api";
import { ProblemCard } from "../components/ProblemCard";
import { Card, ErrorBox, Loading, PageHeader, ProgressBar, StaleBanner, ClassBadge } from "../components/ui";

export default function Practice() {
  const { handle = "" } = useParams();
  const recs = useApi(() => api.recommendations(handle), [handle]);
  const [busy, setBusy] = useState<string | null>(null);

  if (recs.error) return <ErrorBox error={recs.error} />;
  if (recs.loading || !recs.data) return <Loading what="Building today's set" />;
  const d = recs.data;
  const done = d.daily.filter((r) => r.problem.solved_by_me).length;
  const today = new Date().toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" });

  const act = async (key: string, fn: () => Promise<unknown>) => {
    setBusy(key);
    try { await fn(); await recs.reload(true); } finally { setBusy(null); }
  };

  return (
    <div>
      <StaleBanner meta={d.meta} />
      <PageHeader title="Today's practice" subtitle={`${today} · built for rating ${d.rating_used}`} />

      <div className="mb-6 rounded-2xl border border-slate-200 bg-surface p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="text-sm font-medium text-slate-700">{done === d.daily.length && d.daily.length ? "All done for today 🎉" : `${done} of ${d.daily.length} solved`}</div>
          <div className="flex flex-wrap gap-3 text-xs text-slate-500">
            <span><span className="font-semibold text-orange-600">Learn</span> on CSES</span>
            <span><span className="font-semibold text-blue-600">Practise</span> on Codeforces</span>
            <span><span className="font-semibold text-violet-600">Stretch</span> 200–300 above you</span>
          </div>
        </div>
        <ProgressBar value={done} total={d.daily.length || 5} className="mt-3 h-2.5" color="bg-emerald-500" />
      </div>

      {d.beginner_mode && (
        <div className="mb-5 flex gap-2 rounded-xl border border-sky-200 bg-sky-50 px-4 py-3 text-sm text-sky-900">
          <Info className="mt-0.5 h-4 w-4 shrink-0" />
          No Codeforces submissions yet, so this set starts with CSES Introductory and Sorting and Searching, then Codeforces 800–1000.
        </div>
      )}

      <div className="space-y-3">
        {d.daily.map((r, i) => (
          <ProblemCard
            key={r.problem.source + r.problem.id}
            rec={r}
            index={i + 1}
            handle={handle}
            busy={busy === r.problem.id}
            onSkip={() => act(r.problem.id, () => api.skip(handle, r.problem.source, r.problem.id))}
            onToggleSolved={(solved) => act(r.problem.id, () => api.markCses(handle, r.problem.id, solved))}
          />
        ))}
      </div>
      <p className="mt-4 flex items-center gap-1.5 text-xs text-slate-500">
        <Info className="h-3.5 w-3.5" /> Solved a Codeforces problem? Press Sync. Problems shown here stay away for 14 days unless you skip them.
      </p>

      {d.topic_paths.length > 0 && (
        <Card className="mt-8" title="Your learning paths" subtitle="Learn the technique on CSES, then Apply unlocks 10 Codeforces problems">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {d.topic_paths.map((t) => (
              <Link key={t.tag} to={`/u/${handle}/topics?tag=${encodeURIComponent(t.tag)}`}
                className="rounded-xl border border-slate-200 p-4 transition hover:border-indigo-200 hover:bg-indigo-50/30">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold capitalize text-slate-800">{t.tag}</span>
                  <ClassBadge cls={t.classification} />
                </div>
                <div className="mt-3 flex items-center justify-between text-xs text-slate-500">
                  <span>Learn {t.learn_solved}/{t.learn.length}</span>
                  <span className="inline-flex items-center gap-1">
                    {t.apply_unlocked ? <Unlock className="h-3.5 w-3.5 text-emerald-600" /> : <Lock className="h-3.5 w-3.5" />}
                    Apply {t.apply_unlocked ? "unlocked" : "locked"}
                  </span>
                </div>
                <ProgressBar value={t.learn_solved} total={Math.max(1, Math.min(3, t.learn.length))} className="mt-2 h-1.5" color="bg-orange-500" />
              </Link>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
