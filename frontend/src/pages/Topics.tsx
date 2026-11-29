import { useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { Lock, Search } from "lucide-react";
import { api, useApi, type TagStat } from "../api";
import { ProblemCard } from "../components/ProblemCard";
import { ToolsButton } from "../components/ProblemTools";
import { GuideBody } from "./Guides";
import {
  Card, ClassBadge, Difficulty, Empty, ErrorBox, ExtLink, Loading, PageHeader, ProgressBar, ResourceLink, SolvedMark, StaleBanner, Tags, cx, pct,
} from "../components/ui";

function Metric({ k, v, sub }: { k: string; v: string; sub?: string }) {
  return (
    <div className="rounded-xl border border-slate-100 bg-slate-50/60 p-3.5">
      <div className="text-xs font-medium text-slate-500">{k}</div>
      <div className="mt-0.5 text-xl font-bold text-slate-900">{v}</div>
      {sub && <div className="text-[11px] text-slate-500">{sub}</div>}
    </div>
  );
}

function StatGrid({ s }: { s: TagStat }) {
  const parts: [string, number, number][] = [["Gap vs your level", s.g, 0.35], ["Failure rate", s.f, 0.25], ["Below your rating", s.h, 0.25], ["Time since practice", s.d, 0.15]];
  return (
    <div className="grid gap-4 lg:grid-cols-5">
      <div className="grid grid-cols-2 gap-3 lg:col-span-3 lg:grid-cols-3">
        <Metric k="Solved" v={String(s.solved)} sub={`${s.solved_cf} CF + ${s.solved_cses} CSES`} />
        <Metric k="Typical at your level" v={String(Math.round(s.expected_solved))} sub={`${pct(s.share_at_level)} of problems`} />
        <Metric k="Failed submissions" v={s.submissions ? pct(s.fail_rate) : "—"} sub={`${s.submissions} submissions`} />
        <Metric k="Avg. rating solved" v={s.avg_rating ? String(Math.round(s.avg_rating)) : "—"} sub="Codeforces only" />
        <Metric k="Last solved" v={s.days_since_last == null ? "Never" : `${Math.round(s.days_since_last)}d ago`} />
        <Metric k="Weakness W" v={s.weakness.toFixed(2)} sub="0 = strong, 1 = weak" />
      </div>
      <div className="rounded-xl border border-slate-100 p-4 lg:col-span-2">
        <div className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-400">What drives W</div>
        <div className="space-y-3">
          {parts.map(([label, v, w]) => (
            <div key={label}>
              <div className="flex justify-between text-xs"><span className="text-slate-600">{label} <span className="text-slate-400">×{w}</span></span><span className="font-mono text-slate-700">{v.toFixed(2)}</span></div>
              <ProgressBar value={v} total={1} className="mt-1 h-1.5" color="bg-indigo-500" />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function TopicDetail({ handle, tag }: { handle: string; tag: string }) {
  const topic = useApi(() => api.topic(handle, tag), [handle, tag]);
  const guides = useApi(() => api.guides(), []);
  const [showGuide, setShowGuide] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  if (topic.error) return <ErrorBox error={topic.error} />;
  if (!topic.data) return <Loading what={`Loading ${tag}`} rows={2} />;
  const { stat, path } = topic.data;
  const need = Math.min(3, path.learn.length);
  const guide = guides.data?.guides.find((g) => g.tag === tag);
  return (
    <div className="space-y-5">
      <StaleBanner meta={topic.data.meta} />
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-2xl font-bold capitalize tracking-tight text-slate-900">{tag}</h2>
        {stat && <ClassBadge cls={stat.classification} />}
        <span className="ml-auto"><ResourceLink name={path.resource_name} url={path.resource_url} /></span>
      </div>
      {stat ? <StatGrid s={stat} /> : <p className="text-sm text-slate-500">This tag is rare at your level, so it isn't scored.</p>}
      {guide && (
        <Card title={`Guide: ${guide.title}`} subtitle="How to spot it, key ideas and pitfalls"
          right={<button type="button" onClick={() => setShowGuide((v) => !v)} className="text-sm font-medium text-indigo-700 hover:underline">{showGuide ? "Hide" : "Read the guide"}</button>}
          padded={showGuide}>
          {showGuide ? <GuideBody g={guide} /> : <p className="px-5 py-3 text-sm text-slate-600">{guide.summary}</p>}
        </Card>
      )}

      <Card title={<span className="flex items-center gap-2"><span className="grid h-6 w-6 place-items-center rounded-full bg-orange-100 text-xs font-bold text-orange-700">1</span> Learn on CSES</span>}
        subtitle="Classic problems that teach the standard technique" right={<span className="text-sm text-slate-500">{path.learn_solved}/{path.learn.length} solved</span>}>
        {path.learn.length === 0 ? (
          <p className="text-sm text-slate-500">No CSES problems map to this tag, so Apply is open straight away.</p>
        ) : (
          <div className="space-y-3">
            {path.learn.map((r) => (
              <ProblemCard key={r.problem.id} rec={r} handle={handle} busy={busy === r.problem.id}
                onToggleSolved={async (solved) => {
                  setBusy(r.problem.id);
                  try { await api.markCses(handle, r.problem.id, solved); await topic.reload(true); } finally { setBusy(null); }
                }} />
            ))}
          </div>
        )}
      </Card>

      <Card padded={false}
        title={<span className="flex items-center gap-2"><span className="grid h-6 w-6 place-items-center rounded-full bg-blue-100 text-xs font-bold text-blue-700">2</span> Apply on Codeforces</span>}
        subtitle="10 contest problems in your band, easiest first"
        right={!path.apply_unlocked && <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600"><Lock className="h-3.5 w-3.5" /> Solve {need - path.learn_solved} more Learn problem{need - path.learn_solved === 1 ? "" : "s"}</span>}>
        <div className={cx("overflow-x-auto", !path.apply_unlocked && "pointer-events-none select-none opacity-40 blur-[1.5px]")}>
          {path.apply.length === 0 ? <Empty title="No unsolved problems with this tag in your band" /> : (
            <table className="w-full min-w-[520px] text-sm">
              <tbody className="divide-y divide-slate-100">
                {path.apply.map((r, i) => (
                  <tr key={r.problem.id} className="hover:bg-slate-50">
                    <td className="w-12 px-5 py-3 font-mono text-xs text-slate-400">{i + 1}</td>
                    <td className="px-2 py-3"><ExtLink href={r.problem.url} icon className="font-medium text-slate-800">{r.problem.title}</ExtLink></td>
                    <td className="px-2 py-3"><Tags tags={r.problem.tags} handle={handle} max={3} /></td>
                    <td className="px-2 py-3 text-right"><Difficulty p={r.problem} /></td>
                    <td className="w-10 px-2 py-3"><SolvedMark solved={r.problem.solved_by_me} /></td>
                    <td className="w-20 px-5 py-3 text-right"><ToolsButton p={r.problem} handle={handle} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </Card>
    </div>
  );
}

export default function Topics() {
  const { handle = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const [q, setQ] = useState("");
  const analysis = useApi(() => api.analysis(handle), [handle]);
  const tag = params.get("tag") ?? analysis.data?.tags[0]?.tag ?? null;

  if (analysis.error) return <ErrorBox error={analysis.error} />;
  if (!analysis.data) return <Loading what="Analysing" />;
  const tags = analysis.data.tags.filter((t) => t.tag.includes(q.toLowerCase()));
  const color = (c: string) => (c === "weak" ? "bg-rose-500" : c === "developing" ? "bg-amber-500" : "bg-emerald-500");

  return (
    <div>
      <PageHeader title="Topics" subtitle="Every Codeforces tag that matters at your level, weakest first" />
      <div className="grid gap-6 lg:grid-cols-[260px_1fr]">
        <aside className="lg:sticky lg:top-8 lg:self-start">
          <div className="rounded-2xl border border-slate-200 bg-surface p-2 shadow-sm">
            <label className="mb-1 flex items-center gap-2 rounded-lg bg-slate-50 px-3 py-2">
              <Search className="h-4 w-4 text-slate-400" />
              <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filter tags" className="w-full bg-transparent text-sm outline-none" />
            </label>
            <ul className="max-h-[60vh] space-y-0.5 overflow-y-auto lg:max-h-[calc(100vh-180px)]">
              {tags.map((t) => (
                <li key={t.tag}>
                  <button onClick={() => setParams({ tag: t.tag })}
                    className={cx("w-full rounded-lg px-3 py-2 text-left transition", t.tag === tag ? "bg-indigo-50" : "hover:bg-slate-50")}>
                    <div className="flex items-center justify-between gap-2 text-sm">
                      <span className={cx("truncate capitalize", t.tag === tag ? "font-semibold text-indigo-700" : "text-slate-700")}>{t.tag}</span>
                      <span className="font-mono text-xs text-slate-500">{t.weakness.toFixed(2)}</span>
                    </div>
                    <ProgressBar value={t.weakness} total={1} className="mt-1.5 h-1" color={color(t.classification)} />
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </aside>
        <div className="min-w-0">{tag ? <TopicDetail key={tag} handle={handle} tag={tag} /> : <Empty title="No tags yet" />}</div>
      </div>
    </div>
  );
}
