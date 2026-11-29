import { Link, useParams } from "react-router-dom";
import {
  Bar, BarChart, CartesianGrid, Cell, Line, LineChart, PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { ArrowRight, Award, BookOpenCheck, CheckCircle2, Swords, TrendingUp } from "lucide-react";
import { api, useApi } from "../api";
import { CF_COLOR, useChart } from "../components/chart";
import { Card, Chip, ErrorBox, Loading, ProgressBar, RatingText, Stat, StaleBanner, pct } from "../components/ui";
import { nextRank, rankFor } from "../rank";

const fmtDate = (t: number) => {
  const d = new Date(t * 1000);
  return `${d.toLocaleString("en", { month: "short" })} ’${String(d.getFullYear()).slice(2)}`;
};

export default function Dashboard() {
  const ch = useChart();
  const { handle = "" } = useParams();
  const profile = useApi(() => api.profile(handle), [handle]);
  const analysis = useApi(() => api.analysis(handle), [handle]);
  const cses = useApi(() => api.cses(handle), [handle]);

  if (profile.error) return <ErrorBox error={profile.error} />;
  if (profile.loading || !profile.data) return <Loading what="Loading your profile" rows={4} />;
  const p = profile.data;
  const a = analysis.data;
  const rank = rankFor(p.rating);
  const next = nextRank(p.rating);
  const base = p.rating ?? 0;
  const contests = p.contests.map((c) => ({ time: c.time, rating: c.new_rating, name: c.contest_name, delta: c.new_rating - c.old_rating }));
  const last = contests[contests.length - 1];
  const radar = a ? [...a.tags].sort((x, y) => y.share_at_level - x.share_at_level).slice(0, 10).map((t) => ({ tag: t.tag, strength: t.strength })) : [];
  const focus = a ? a.tags.slice(0, 4) : [];
  const csesTotal = cses.data?.sections.reduce((s, x) => s + x.total, 0) ?? 400;

  return (
    <div className="space-y-6">
      <StaleBanner meta={p.meta} />

      {/* hero */}
      <section className="relative overflow-hidden rounded-2xl border border-slate-200 bg-surface p-6 shadow-sm">
        <div className="pointer-events-none absolute -right-20 -top-24 h-64 w-64 rounded-full opacity-10 blur-2xl" style={{ background: rank.color }} />
        <div className="relative flex flex-wrap items-center gap-5">
          {p.avatar && !p.avatar.includes("no-title") ? (
            <img src={p.avatar} alt="" className="h-16 w-16 rounded-2xl object-cover ring-4 ring-slate-50" onError={(e) => { e.currentTarget.style.display = "none"; }} />
          ) : (
            <div className="grid h-16 w-16 place-items-center rounded-2xl text-2xl font-bold text-white" style={{ background: rank.color }}>{p.handle.slice(0, 1).toUpperCase()}</div>
          )}
          <div className="min-w-0 flex-1">
            <div className="text-sm font-medium" style={{ color: rank.color }}>{p.rating ? rank.name : "Unrated"}</div>
            <h1 className="truncate text-3xl font-extrabold tracking-tight" style={{ color: p.rating ? rank.color : "var(--color-slate-900)" }}>{p.handle}</h1>
            <div className="mt-1 text-sm text-slate-500">
              Rating <RatingText rating={p.rating} className="font-semibold" />
              {p.max_rating != null && <> · max <RatingText rating={p.max_rating} className="font-semibold" /></>}
              {last && <> · last contest <span className={last.delta >= 0 ? "font-semibold text-emerald-600" : "font-semibold text-rose-600"}>{last.delta >= 0 ? "+" : ""}{last.delta}</span></>}
            </div>
          </div>
          {next && (
            <div className="w-full rounded-xl bg-slate-50 p-4 sm:w-72">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Next: <span style={{ color: next.color }}>{next.name}</span></span>
                <span className="font-mono">{Math.max(0, next.min - base)} to go</span>
              </div>
              <ProgressBar value={base - rank.min} total={next.min - rank.min} className="mt-2 h-2" color="bg-indigo-600" />
              <div className="mt-2 text-xs text-slate-500">
                Work in <span className="font-semibold text-slate-700">{Math.max(800, base - 100)}–{base + 300}</span>: that's where your daily set comes from.
              </div>
            </div>
          )}
        </div>
      </section>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat icon={<CheckCircle2 className="h-5 w-5" />} label="Codeforces solved" value={p.total_solved_cf.toLocaleString()} sub={`${p.total_submissions.toLocaleString()} submissions`} />
        <Stat icon={<BookOpenCheck className="h-5 w-5" />} accent="amber" label="CSES solved" value={p.total_solved_cses} sub={`of ${csesTotal}`} />
        <Stat icon={<Swords className="h-5 w-5" />} accent="sky" label="Rated contests" value={p.contests.length} />
        <Stat icon={<Award className="h-5 w-5" />} accent="rose" label="Weak topics" value={a ? a.weak.length : "…"} sub={a ? `${a.developing.length} developing · ${a.strong.length} strong` : undefined} />
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-3" title="Focus areas" subtitle="Your highest weakness scores (W). Higher means more practice needed."
          right={<Link to={`/u/${handle}/practice`} className="inline-flex items-center gap-1 text-sm font-medium text-indigo-600 hover:text-indigo-700">Today's set <ArrowRight className="h-4 w-4" /></Link>}>
          {analysis.error ? <p className="text-sm text-rose-600">{analysis.error.message}</p> : !a ? <p className="text-sm text-slate-500">Analysing…</p> : (
            <ul className="space-y-4">
              {focus.map((t) => (
                <li key={t.tag}>
                  <div className="flex items-center justify-between gap-3">
                    <Link to={`/u/${handle}/topics?tag=${encodeURIComponent(t.tag)}`} className="font-medium capitalize text-slate-800 hover:text-indigo-700">{t.tag}</Link>
                    <span className="font-mono text-sm font-semibold text-slate-700">{t.weakness.toFixed(2)}</span>
                  </div>
                  <ProgressBar value={t.weakness} total={1} className="mt-1.5 h-1.5"
                    color={t.classification === "weak" ? "bg-rose-500" : t.classification === "developing" ? "bg-amber-500" : "bg-emerald-500"} />
                  <div className="mt-1 text-xs text-slate-500">
                    Solved {t.solved} (typical at your level: {Math.round(t.expected_solved)}) · {t.submissions ? `${pct(t.fail_rate)} failed submissions` : "no submissions yet"}
                    {t.days_since_last != null && t.days_since_last > 30 && <> · last solve {Math.round(t.days_since_last)} days ago</>}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card className="lg:col-span-2" title="All topics">
          {a && (
            <div className="space-y-4">
              {(["weak", "developing", "strong"] as const).map((cls) => (
                <div key={cls}>
                  <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">{cls} · {a[cls].length}</div>
                  <div className="flex flex-wrap gap-1.5">
                    {a[cls].length === 0 ? <span className="text-xs text-slate-400">None</span> : a[cls].map((t) => <Chip key={t} tag={t} cls={cls} handle={handle} />)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Rating history" right={<TrendingUp className="h-4 w-4 text-slate-400" />}>
          {contests.length === 0 ? (
            <p className="py-20 text-center text-sm text-slate-500">No rated contests yet. Your first contest will show up here.</p>
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={contests} margin={{ left: -12, right: 8, top: 8 }}>
                <CartesianGrid stroke={ch.grid} vertical={false} />
                <XAxis dataKey="time" tickFormatter={fmtDate} tick={ch.axis} minTickGap={40} axisLine={false} tickLine={false} />
                <YAxis domain={[(m: number) => Math.floor((m - 50) / 100) * 100, (m: number) => Math.ceil((m + 50) / 100) * 100]} tick={ch.axis} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={ch.tooltip} labelFormatter={(t) => new Date(Number(t) * 1000).toLocaleDateString()}
                  formatter={(v, _n, item) => [`${v} (${(item.payload as { delta: number }).delta >= 0 ? "+" : ""}${(item.payload as { delta: number }).delta})`, (item.payload as { name: string }).name]} />
                <Line type="monotone" dataKey="rating" stroke={CF_COLOR} strokeWidth={2} dot={false} activeDot={{ r: 5, strokeWidth: 2, stroke: ch.sep }} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </Card>
        <Card title="Solved by difficulty" subtitle="Codeforces problems with a rating">
          {p.solved_by_rating.length === 0 ? (
            <p className="py-20 text-center text-sm text-slate-500">No rated Codeforces problems solved yet.</p>
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={p.solved_by_rating} margin={{ left: -12, right: 8, top: 8 }}>
                <CartesianGrid stroke={ch.grid} vertical={false} />
                <XAxis dataKey="rating" tick={ch.axis} axisLine={false} tickLine={false} />
                <YAxis tick={ch.axis} allowDecimals={false} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={ch.tooltip} cursor={{ fill: ch.cursor }} formatter={(v) => [v, "solved"]} labelFormatter={(l) => `Rating ${l}`} />
                <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                  {p.solved_by_rating.map((b) => <Cell key={b.rating} fill={rankFor(b.rating).color} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Tag strength" subtitle="1 − W for the 10 tags most common at your level">
          {!a ? <p className="text-sm text-slate-500">Analysing…</p> : (
            <ResponsiveContainer width="100%" height={300}>
              <RadarChart data={radar} outerRadius="70%">
                <PolarGrid stroke={ch.grid} />
                <PolarAngleAxis dataKey="tag" tick={{ fontSize: 11, fill: ch.label }} />
                <PolarRadiusAxis domain={[0, 1]} tick={false} axisLine={false} />
                <Tooltip contentStyle={ch.tooltip} formatter={(v) => [Number(v).toFixed(2), "strength"]} />
                <Radar dataKey="strength" stroke={CF_COLOR} fill={CF_COLOR} fillOpacity={0.2} strokeWidth={2} />
              </RadarChart>
            </ResponsiveContainer>
          )}
        </Card>
        <Card title="CSES progress" right={<Link to={`/u/${handle}/cses`} className="text-sm font-medium text-indigo-600 hover:text-indigo-700">Open tracker</Link>}>
          {cses.data && (
            <div className="grid gap-x-6 gap-y-2.5 sm:grid-cols-2">
              {cses.data.sections.map((s) => (
                <div key={s.name}>
                  <div className="flex justify-between text-xs">
                    <span className="truncate text-slate-600">{s.name}</span>
                    <span className="font-mono text-slate-400">{s.solved}/{s.total}</span>
                  </div>
                  <ProgressBar value={s.solved} total={s.total} className="mt-1 h-1.5" color="bg-orange-500" />
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
