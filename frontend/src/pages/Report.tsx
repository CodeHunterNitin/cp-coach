import { useParams, useSearchParams } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CalendarDays, CheckCircle2, ChevronLeft, ChevronRight, Crosshair, Sparkles, Target, TrendingDown, TrendingUp, Trophy } from "lucide-react";
import { api, useApi } from "../api";
import { SERIES, useChart } from "../components/chart";
import { Button, Card, Chip, Difficulty, Empty, ErrorBox, ExtLink, Loading, PageHeader, ProgressBar, StaleBanner, Stat, cx, pct } from "../components/ui";

const d = (s: string, o: Intl.DateTimeFormatOptions) => new Date(s + "T00:00:00").toLocaleDateString(undefined, o);

export default function Report() {
  const { handle = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const weeksAgo = Math.max(0, Number(params.get("w") ?? 0) || 0);
  const rep = useApi(() => api.report(handle, weeksAgo), [handle, weeksAgo]);
  const ch = useChart();
  const go = (w: number) => setParams(w ? { w: String(w) } : {}, { replace: true });

  if (rep.error) return <ErrorBox error={rep.error} />;
  if (!rep.data) return <Loading what="Building your weekly report" rows={4} />;
  const r = rep.data;
  const range = `${d(r.week_start, { month: "short", day: "numeric" })} – ${d(r.week_end, { month: "short", day: "numeric", year: "numeric" })}`;
  const daily = r.daily.map((x) => ({ ...x, label: d(x.day, { weekday: "short" }) }));
  const bandTotal = r.by_band.below + r.by_band.at + r.by_band.above;
  const change = r.prev_total ? Math.round((100 * (r.solved_total - r.prev_total)) / r.prev_total) : null;

  return (
    <div>
      <StaleBanner meta={r.meta} />
      <PageHeader title="Weekly report" subtitle={`${weeksAgo === 0 ? "This week" : weeksAgo === 1 ? "Last week" : `${weeksAgo} weeks ago`} · ${range}`}
        actions={<>
          <Button onClick={() => go(weeksAgo + 1)} title="Previous week"><ChevronLeft className="h-4 w-4" /> Earlier</Button>
          <Button onClick={() => go(weeksAgo - 1)} disabled={weeksAgo === 0} title="Next week">Later <ChevronRight className="h-4 w-4" /></Button>
        </>} />

      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Problems solved" value={r.solved_total} icon={<CheckCircle2 className="h-5 w-5" />} accent="emerald"
          sub={change == null ? `${r.solved_cf} CF · ${r.solved_cses} CSES` : `${change >= 0 ? "+" : ""}${change}% vs the week before`} />
        <Stat label="Active days" value={`${r.active_days}/7`} icon={<CalendarDays className="h-5 w-5" />} accent="indigo" />
        <Stat label="Acceptance" value={r.accept_rate == null ? "—" : pct(r.accept_rate)} icon={<Crosshair className="h-5 w-5" />} accent="sky" sub={`${r.submissions} submissions`} />
        <Stat label="Rating change" value={r.contests.length ? `${r.rating_change >= 0 ? "+" : ""}${r.rating_change}` : "—"} icon={<Trophy className="h-5 w-5" />}
          accent={r.rating_change < 0 ? "rose" : "amber"} sub={r.contests.length ? `${r.contests.length} contest${r.contests.length === 1 ? "" : "s"}` : "No rated contests"} />
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Card title="Highlights" className="lg:col-span-2">
          <ul className="space-y-2.5">
            {r.highlights.map((h) => (
              <li key={h} className="flex gap-2.5 text-sm text-slate-700"><Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />{h}</li>
            ))}
          </ul>
        </Card>
        <Card title="Next week" subtitle="What to aim for">
          <div className="flex items-center gap-3">
            <div className="grid h-11 w-11 place-items-center rounded-xl bg-indigo-50 text-indigo-600"><Target className="h-5 w-5" /></div>
            <div><div className="text-2xl font-bold text-slate-900">{r.target_next_week}</div><div className="text-xs text-slate-500">problems</div></div>
          </div>
          {r.next_focus.length > 0 && (
            <div className="mt-4">
              <div className="mb-2 text-xs font-medium text-slate-500">Focus on</div>
              <div className="flex flex-wrap gap-1.5">{r.next_focus.map((t) => <Chip key={t} tag={t} cls="weak" handle={handle} />)}</div>
            </div>
          )}
        </Card>

        <Card title="Solved per day" className="lg:col-span-2">
          {r.solved_total === 0 ? <Empty title="Nothing solved this week" /> : (
            <div className="h-56">
              <ResponsiveContainer>
                <BarChart data={daily} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
                  <CartesianGrid stroke={ch.grid} vertical={false} />
                  <XAxis dataKey="label" tick={ch.axis} axisLine={false} tickLine={false} />
                  <YAxis tick={ch.axis} allowDecimals={false} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={ch.tooltip} cursor={{ fill: ch.cursor }} formatter={(v) => [v, "solved"]} />
                  <Bar dataKey="count" fill={SERIES[0]} radius={[4, 4, 0, 0]} maxBarSize={36} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>
        <Card title="Difficulty mix" subtitle="Compared with your rating (±100)">
          {bandTotal === 0 ? <p className="text-sm text-slate-500">No rated problems this week.</p> : (
            <div className="space-y-3">
              {([["above", "Above you", "bg-violet-500"], ["at", "At your level", "bg-emerald-500"], ["below", "Below you", "bg-slate-400"]] as const).map(([k, label, color]) => (
                <div key={k}>
                  <div className="flex justify-between text-xs"><span className="text-slate-600">{label}</span><span className="font-mono text-slate-700">{r.by_band[k]}</span></div>
                  <ProgressBar value={r.by_band[k]} total={bandTotal} className="mt-1 h-2" color={color} />
                </div>
              ))}
              {r.avg_rating && <p className="pt-1 text-xs text-slate-500">Average Codeforces rating: <span className="font-semibold text-slate-700">{r.avg_rating}</span></p>}
              {r.hardest && (
                <p className="text-xs text-slate-500">Hardest: <ExtLink href={r.hardest.url} className="font-medium text-slate-700">{r.hardest.title}</ExtLink> <Difficulty rating={r.hardest.rating} /></p>
              )}
            </div>
          )}
        </Card>

        <Card title="Topics practised">
          {r.by_tag.length === 0 ? <p className="text-sm text-slate-500">No topics yet.</p> : (
            <ul className="space-y-2">
              {r.by_tag.map((t) => (
                <li key={t.tag}>
                  <div className="flex justify-between text-xs"><span className="capitalize text-slate-600">{t.tag}</span><span className="font-mono text-slate-700">{t.count}</span></div>
                  <ProgressBar value={t.count} total={r.by_tag[0].count} className="mt-1 h-1.5" color="bg-indigo-500" />
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card title="Weakness changes" subtitle="From your daily analysis snapshots">
          {r.improved.length + r.worsened.length === 0 ? (
            <p className="text-sm text-slate-500">Not enough snapshots yet. They're saved each day you open the app.</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {[...r.improved.map((x) => ({ ...x, up: true })), ...r.worsened.map((x) => ({ ...x, up: false }))].map((x) => (
                <li key={x.tag + x.up} className="flex items-center gap-2">
                  {x.up ? <TrendingDown className="h-4 w-4 text-emerald-600" /> : <TrendingUp className="h-4 w-4 text-rose-600" />}
                  <span className="flex-1 capitalize text-slate-700">{x.tag}</span>
                  <span className={cx("font-mono text-xs", x.up ? "text-emerald-700" : "text-rose-700")}>{x.before.toFixed(2)} → {x.after.toFixed(2)}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card title="Contests">
          {r.contests.length === 0 ? <p className="text-sm text-slate-500">No rated contests this week.</p> : (
            <ul className="space-y-2.5 text-sm">
              {r.contests.map((c) => (
                <li key={c.name}>
                  <div className="font-medium text-slate-800">{c.name}</div>
                  <div className="text-xs text-slate-500">Rank {c.rank.toLocaleString()} · <span className={c.delta >= 0 ? "text-emerald-700" : "text-rose-700"}>{c.delta >= 0 ? "+" : ""}{c.delta}</span> → {c.new_rating}</div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}
