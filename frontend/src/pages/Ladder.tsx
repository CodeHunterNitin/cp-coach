import { useEffect, useRef } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { Filter, Star } from "lucide-react";
import { api, useApi } from "../api";
import { rankFor } from "../rank";
import { ToolsButton } from "../components/ProblemTools";
import { Card, Difficulty, Empty, ErrorBox, ExtLink, Loading, PageHeader, ProgressBar, SolvedMark, StaleBanner, Tags, cx } from "../components/ui";

export default function Ladder() {
  const { handle = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const rating = params.get("rating") ? Number(params.get("rating")) : undefined;
  const tag = params.get("tag") ?? "";
  const ladder = useApi(() => api.ladder(handle, rating, tag || undefined), [handle, rating, tag]);
  const activeRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => { activeRef.current?.scrollIntoView({ block: "nearest", inline: "center" }); }, [ladder.data?.selected_rating]);

  if (ladder.error) return <ErrorBox error={ladder.error} />;
  if (!ladder.data) return <Loading what="Building ladders" />;
  const d = ladder.data;
  const set = (patch: Record<string, string | undefined>) => {
    const next = new URLSearchParams(params);
    Object.entries(patch).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)));
    setParams(next, { replace: true });
  };
  const rung = d.rungs.find((r) => r.rating === d.selected_rating);
  const solved = d.problems.filter((p) => p.solved_by_me).length;
  const totalSolved = d.rungs.reduce((s, r) => s + r.solved, 0);
  const totalAll = d.rungs.reduce((s, r) => s + r.total, 0);

  return (
    <div>
      <StaleBanner meta={d.meta} />
      <PageHeader
        title="Codeforces ladder"
        subtitle="The most-solved problems at every rating. Climb a rung at a time; starred rungs match your level."
        actions={
          <label className="flex items-center gap-2 rounded-lg border border-slate-200 bg-surface px-3 py-1.5 text-sm shadow-sm">
            <Filter className="h-4 w-4 text-slate-400" />
            <select value={tag} onChange={(e) => set({ tag: e.target.value || undefined })} className="max-w-[180px] bg-transparent outline-none">
              <option value="">All topics</option>
              {d.tags.map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </label>
        }
      />

      <div className="mb-5 rounded-2xl border border-slate-200 bg-surface p-3 shadow-sm">
        <div className="scroll-thin flex gap-2 overflow-x-auto pb-1">
          {d.rungs.map((r) => {
            const active = r.rating === d.selected_rating;
            const k = rankFor(r.rating);
            const suggested = d.suggested.includes(r.rating);
            return (
              <button key={r.rating} ref={active ? activeRef : undefined} onClick={() => set({ rating: String(r.rating) })}
                className={cx(
                  "relative w-[76px] shrink-0 rounded-xl border px-2 pb-2 pt-2.5 text-center transition",
                  active ? "border-indigo-500 bg-indigo-50 ring-2 ring-indigo-200" : "border-slate-200 hover:border-slate-300 hover:bg-slate-50",
                )}>
                {suggested && <Star className="absolute right-1.5 top-1.5 h-3 w-3 fill-amber-400 text-amber-400" />}
                <div className="font-mono text-sm font-semibold" style={{ color: k.color }}>{r.rating}</div>
                <div className="mt-0.5 text-[10px] text-slate-500">{r.solved}/{r.total}</div>
                <ProgressBar value={r.solved} total={r.total} className="mt-1.5 h-1" color="bg-emerald-500" />
              </button>
            );
          })}
        </div>
      </div>

      <div className="mb-5 grid gap-4 sm:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-surface p-4 shadow-sm sm:col-span-2">
          <div className="flex items-baseline justify-between">
            <div className="text-sm font-medium text-slate-700">
              Rung <span className="font-mono font-semibold" style={{ color: rankFor(d.selected_rating).color }}>{d.selected_rating}</span>
              {tag && <> · <span className="capitalize">{tag}</span></>}
            </div>
            <div className="text-sm text-slate-500">{solved} / {d.problems.length} solved</div>
          </div>
          <ProgressBar value={solved} total={d.problems.length} className="mt-2 h-2.5" color="bg-emerald-500" />
        </div>
        <div className="rounded-2xl border border-slate-200 bg-surface p-4 shadow-sm">
          <div className="text-sm font-medium text-slate-700">Whole ladder</div>
          <div className="mt-1 text-2xl font-bold text-slate-900">{totalSolved}<span className="text-base font-medium text-slate-400"> / {totalAll}</span></div>
        </div>
      </div>

      <Card padded={false}>
        {ladder.loading && <div className="h-1 animate-pulse bg-indigo-200" />}
        {d.problems.length === 0 ? (
          <Empty title="No problems on this rung">{rung ? "" : "Try another rating or remove the topic filter."}</Empty>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-sm">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/80 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <th className="w-12 px-4 py-3">#</th>
                  <th className="px-2 py-3">Problem</th>
                  <th className="px-2 py-3">Topics</th>
                  <th className="px-2 py-3 text-right">Difficulty</th>
                  <th className="px-2 py-3 text-right">Solved by</th>
                  <th className="w-16 px-2 py-3 text-center">Status</th>
                  <th className="w-20 px-4 py-3" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {d.problems.map((p, i) => (
                  <tr key={p.id} className={cx("transition hover:bg-slate-50", p.solved_by_me && "bg-emerald-50/50 hover:bg-emerald-50")}>
                    <td className="px-4 py-3 font-mono text-xs text-slate-400">{i + 1}</td>
                    <td className="px-2 py-3">
                      <ExtLink href={p.url} className="font-medium text-slate-800">{p.title}</ExtLink>
                      <div className="font-mono text-[11px] text-slate-400">{p.id}</div>
                    </td>
                    <td className="px-2 py-3"><Tags tags={p.tags} handle={handle} max={3} /></td>
                    <td className="px-2 py-3 text-right"><Difficulty p={p} /></td>
                    <td className="px-2 py-3 text-right font-mono text-xs text-slate-500">{p.solvers?.toLocaleString() ?? "—"}</td>
                    <td className="px-2 py-3"><div className="flex justify-center"><SolvedMark solved={p.solved_by_me} /></div></td>
                    <td className="px-4 py-3 text-right"><ToolsButton p={p} handle={handle} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      <p className="mt-3 text-xs text-slate-500">Solved status comes from your Codeforces submissions. Press Sync after solving to update it.</p>
    </div>
  );
}
