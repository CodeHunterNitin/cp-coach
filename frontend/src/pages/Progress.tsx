import { useParams } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CalendarDays, Flame, Trophy, Zap } from "lucide-react";
import { api, useApi, type Progress } from "../api";
import { CF_COLOR, CSES_COLOR, SERIES, useChart } from "../components/chart";
import { Card, ErrorBox, Loading, PageHeader, Stat, StaleBanner } from "../components/ui";

const short = (d: string) => new Date(d + "T00:00:00").toLocaleDateString(undefined, { month: "short", day: "numeric" });
// sequential single-hue ramp (light -> dark) for solve counts
const RAMP_LIGHT = ["#f1f5f9", "#bbf7d0", "#4ade80", "#16a34a", "#166534"];
const RAMP_DARK = ["#1c2638", "#14532d", "#15803d", "#22c55e", "#86efac"];
const level = (n: number) => (n === 0 ? 0 : n === 1 ? 1 : n <= 3 ? 2 : n <= 6 ? 3 : 4);

function Heatmap({ days }: { days: Progress["daily_counts"] }) {
  const ch = useChart();
  const RAMP = ch.dark ? RAMP_DARK : RAMP_LIGHT;
  if (days.length === 0) return null;
  const first = new Date(days[0].day + "T00:00:00");
  const offset = first.getDay(); // 0 = Sunday
  const cells = [...Array(offset).fill(null), ...days];
  const weeks = Math.ceil(cells.length / 7);
  const size = 13, gap = 3, left = 26, top = 16;
  const months: { x: number; label: string }[] = [];
  for (let w = 0; w < weeks; w++) {
    const c = cells[w * 7] ?? cells[w * 7 + 6];
    if (!c) continue;
    const d = new Date(c.day + "T00:00:00");
    if (d.getDate() <= 7) months.push({ x: left + w * (size + gap), label: d.toLocaleString("en", { month: "short" }) });
  }
  return (
    <div className="overflow-x-auto">
      <svg width={left + weeks * (size + gap)} height={top + 7 * (size + gap)} className="block" role="img" aria-label="Problems solved per day over the last year">
        {months.map((m) => <text key={m.x} x={m.x} y={10} fontSize={10} fill={ch.muted}>{m.label}</text>)}
        {["Mon", "Wed", "Fri"].map((d, i) => <text key={d} x={0} y={top + (1 + 2 * i) * (size + gap) + 9} fontSize={9} fill={ch.muted}>{d}</text>)}
        {cells.map((c, i) => c && (
          <rect key={c.day} x={left + Math.floor(i / 7) * (size + gap)} y={top + (i % 7) * (size + gap)} width={size} height={size} rx={2.5} fill={RAMP[level(c.count)]}>
            <title>{`${c.count} solved on ${new Date(c.day + "T00:00:00").toLocaleDateString()}`}</title>
          </rect>
        ))}
      </svg>
      <div className="mt-2 flex items-center justify-end gap-1.5 text-[11px] text-slate-500">
        Less {RAMP.map((c) => <span key={c} className="inline-block h-2.5 w-2.5 rounded-[3px]" style={{ background: c }} />)} More
      </div>
    </div>
  );
}

export default function ProgressPage() {
  const ch = useChart();
  const { handle = "" } = useParams();
  const prog = useApi(() => api.progress(handle), [handle]);
  if (prog.error) return <ErrorBox error={prog.error} />;
  if (!prog.data) return <Loading what="Loading your progress" rows={4} />;
  const d = prog.data;

  const latest = d.snapshots[d.snapshots.length - 1]?.weakness ?? {};
  const tags = Object.entries(latest).sort((a, b) => b[1] - a[1]).slice(0, 6).map(([t]) => t);
  const snapRows = d.snapshots.map((s) => ({ day: s.day, ...Object.fromEntries(tags.map((t) => [t, s.weakness[t]])) }));
  const last4 = d.solved_per_week.slice(-4).reduce((a, w) => a + w.codeforces + w.cses, 0);
  const yearTotal = d.daily_counts.reduce((a, x) => a + x.count, 0);
  const plural = (n: number, w: string) => `${n} ${w}${n === 1 ? "" : "s"}`;

  return (
    <div className="space-y-6">
      <StaleBanner meta={d.meta} />
      <PageHeader title="Progress" subtitle="Consistency beats intensity. Keep the streak alive." />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat icon={<Flame className="h-5 w-5" />} accent="rose" label="Current streak" value={plural(d.current_streak, "day")} />
        <Stat icon={<Trophy className="h-5 w-5" />} accent="amber" label="Longest streak" value={plural(d.longest_streak, "day")} />
        <Stat icon={<Zap className="h-5 w-5" />} label="Solved, last 4 weeks" value={last4} />
        <Stat icon={<CalendarDays className="h-5 w-5" />} accent="emerald" label="Solved, last year" value={yearTotal.toLocaleString()} sub={`${d.total_active_days} active days in total`} />
      </div>

      <Card title="Activity" subtitle="Problems solved per day on Codeforces and CSES, last 12 months">
        <Heatmap days={d.daily_counts} />
      </Card>

      <Card title="Problems solved per week" subtitle="Last 26 weeks">
        <ResponsiveContainer width="100%" height={260}>
          <BarChart data={d.solved_per_week} margin={{ left: -12, right: 8, top: 8 }}>
            <CartesianGrid stroke={ch.grid} vertical={false} />
            <XAxis dataKey="week_start" tickFormatter={short} tick={ch.axis} minTickGap={30} axisLine={false} tickLine={false} />
            <YAxis tick={ch.axis} allowDecimals={false} axisLine={false} tickLine={false} />
            <Tooltip contentStyle={ch.tooltip} cursor={{ fill: ch.cursor }} labelFormatter={(l) => `Week of ${short(String(l))}`} />
            <Legend wrapperStyle={{ fontSize: 12 }} iconType="circle" />
            <Bar dataKey="codeforces" name="Codeforces" stackId="s" fill={CF_COLOR} stroke={ch.sep} strokeWidth={1} />
            <Bar dataKey="cses" name="CSES" stackId="s" fill={CSES_COLOR} stroke={ch.sep} strokeWidth={1} radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </Card>

      <Card title="Weakness over time" subtitle="W for your 6 weakest tags. Lower is better.">
        {d.snapshots.length < 2 ? (
          <p className="py-10 text-center text-sm text-slate-500">
            CP Coach saves a snapshot of your topic scores each day you open it. Come back tomorrow to see the trend start.
          </p>
        ) : (
          <ResponsiveContainer width="100%" height={280}>
            <LineChart data={snapRows} margin={{ left: -12, right: 8, top: 8 }}>
              <CartesianGrid stroke={ch.grid} vertical={false} />
              <XAxis dataKey="day" tickFormatter={short} tick={ch.axis} axisLine={false} tickLine={false} />
              <YAxis domain={[0, 1]} tick={ch.axis} axisLine={false} tickLine={false} />
              <Tooltip contentStyle={ch.tooltip} formatter={(v) => Number(v).toFixed(2)} />
              <Legend wrapperStyle={{ fontSize: 12 }} iconType="circle" />
              {tags.map((t, i) => <Line key={t} dataKey={t} stroke={SERIES[i]} strokeWidth={2} dot={{ r: 4 }} activeDot={{ r: 6 }} />)}
            </LineChart>
          </ResponsiveContainer>
        )}
      </Card>
    </div>
  );
}
