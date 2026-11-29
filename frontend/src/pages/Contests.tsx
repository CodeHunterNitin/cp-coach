import { useState, type FormEvent } from "react";
import { useParams } from "react-router-dom";
import { Bell, BellOff, CalendarPlus, CheckSquare, Download, Flag, Gauge, Target, TrendingUp } from "lucide-react";
import { api, useApi, type UpcomingContest } from "../api";
import { rankFor } from "../rank";
import { Button, Card, Empty, ErrorBox, ExtLink, Loading, PageHeader, ProgressBar, RatingText, StaleBanner, Stat, cx } from "../components/ui";

export const REMINDER_OPTIONS = [
  { v: 15, label: "15 min before" }, { v: 30, label: "30 min before" }, { v: 60, label: "1 hour before" },
  { v: 180, label: "3 hours before" }, { v: 1440, label: "1 day before" },
];

const when = (t: number) => new Date(t * 1000).toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
const len = (s: number) => `${Math.floor(s / 3600)}h${s % 3600 ? ` ${Math.round((s % 3600) / 60)}m` : ""}`;
function countdown(t: number) {
  const s = t - Date.now() / 1000;
  if (s <= 0) return "running now";
  const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60);
  return d ? `in ${d}d ${h}h` : h ? `in ${h}h ${m}m` : `in ${m}m`;
}

async function askNotify() {
  try {
    if ("Notification" in window && Notification.permission === "default") await Notification.requestPermission();
  } catch { /* unsupported */ }
}

function ContestRow({ c, handle, onChange }: { c: UpcomingContest; handle: string; onChange: () => void }) {
  const [busy, setBusy] = useState(false);
  const minutes = c.reminder_minutes ?? 60;
  const set = async (v: number | null) => {
    setBusy(true);
    try {
      if (v != null) await askNotify();
      await api.setReminder(handle, c.id, v);
      onChange();
    } finally { setBusy(false); }
  };
  return (
    <li className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center">
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[11px] font-semibold text-slate-600">{c.kind}</span>
          {c.rated_for_you
            ? <span className="rounded-md bg-emerald-50 px-1.5 py-0.5 text-[11px] font-semibold text-emerald-700 ring-1 ring-emerald-200">Rated for you</span>
            : <span className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-500">Unrated for you</span>}
          <span className="text-xs font-medium text-indigo-700">{countdown(c.start)}</span>
        </div>
        <ExtLink href={c.url} icon className="mt-1 font-semibold text-slate-900">{c.name}</ExtLink>
        <div className="text-xs text-slate-500">{when(c.start)} · {len(c.duration)}</div>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <label className={cx("flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium",
          c.reminder_minutes != null ? "border-indigo-200 bg-indigo-50 text-indigo-700" : "border-slate-200 text-slate-600")}>
          {c.reminder_minutes != null ? <Bell className="h-3.5 w-3.5" /> : <BellOff className="h-3.5 w-3.5" />}
          <select disabled={busy} value={c.reminder_minutes ?? ""} onChange={(e) => set(e.target.value ? Number(e.target.value) : null)}
            className="bg-transparent outline-none" aria-label={`Reminder for ${c.name}`}>
            <option value="">No reminder</option>
            {REMINDER_OPTIONS.map((o) => <option key={o.v} value={o.v}>{o.label}</option>)}
          </select>
        </label>
        <a href={c.calendar_url} target="_blank" rel="noreferrer" title="Add to Google Calendar"
          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50">
          <CalendarPlus className="h-3.5 w-3.5" /> Google
        </a>
        <a href={api.icsUrl(c.id, minutes)} title="Download a calendar file with an alarm (Apple Calendar, Outlook)"
          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50">
          <Download className="h-3.5 w-3.5" /> .ics
        </a>
      </div>
    </li>
  );
}

export default function Contests() {
  const { handle = "" } = useParams();
  const data = useApi(() => api.contests(handle), [handle]);
  const [target, setTarget] = useState<string>("");
  const [saving, setSaving] = useState(false);

  if (data.error) return <ErrorBox error={data.error} />;
  if (!data.data) return <Loading what="Loading upcoming contests" />;
  const d = data.data;
  const p = d.plan;
  const save = async (e: FormEvent) => {
    e.preventDefault();
    const t = Number(target);
    if (!Number.isFinite(t) || t < 800 || t > 4000) return;
    setSaving(true);
    try { await api.setGoal(handle, t); setTarget(""); await data.reload(true); } finally { setSaving(false); }
  };
  const rated = d.upcoming.filter((c) => c.rated_for_you).length;
  const notifyState = "Notification" in window ? Notification.permission : "unsupported";

  return (
    <div>
      <StaleBanner meta={d.meta} />
      <PageHeader title="Contests & rating plan" subtitle="Your target, how many contests it should take, and the rated rounds coming up." />

      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Current rating" value={<RatingText rating={d.rating} />} icon={<Gauge className="h-5 w-5" />} accent="indigo" sub={rankFor(d.rating).name} />
        <Stat label="Target" value={<RatingText rating={p.target} />} icon={<Target className="h-5 w-5" />} accent="emerald" sub={d.target_is_default ? "next rank (default)" : rankFor(p.target).name} />
        <Stat label="Gap" value={p.gap ? `+${p.gap}` : "Reached"} icon={<TrendingUp className="h-5 w-5" />} accent="amber" sub={`~${p.avg_gain} per contest`} />
        <Stat label="Contests needed" value={p.contests_needed || "0"} icon={<Flag className="h-5 w-5" />} accent="sky" sub={`${rated} rated for you coming up`} />
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Card title="Your target" subtitle="Set a rating goal" className="lg:col-span-1">
          <form onSubmit={save} className="flex gap-2">
            <input type="number" min={800} max={4000} step={50} value={target} onChange={(e) => setTarget(e.target.value)} placeholder={String(p.target)}
              className="w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-sm text-slate-800 outline-none focus:border-indigo-300 focus:ring-2 focus:ring-indigo-100" />
            <Button type="submit" variant="primary" disabled={saving || !target}>{saving ? "Saving" : "Save"}</Button>
          </form>
          <div className="mt-4">
            <div className="flex justify-between text-xs text-slate-500"><span>{d.rating}</span><span>{p.target}</span></div>
            <ProgressBar value={Math.max(0, d.rating - 800)} total={Math.max(1, p.target - 800)} className="mt-1 h-2.5" color="bg-emerald-500" />
          </div>
          <p className="mt-3 text-xs leading-relaxed text-slate-500">
            The estimate uses your average rating gain over your last 10 contests, discounted by how often you lost rating.
            Practise at <span className="font-semibold text-slate-700">{p.practice_band[0]}–{p.practice_band[1]}</span>.
          </p>
        </Card>

        <Card title="Projected path" subtitle="If each rated round goes like your average" className="lg:col-span-2">
          {p.milestones.length === 0 ? <p className="text-sm text-slate-500">No rated rounds for you in the Codeforces schedule yet.</p> : (
            <ol className="relative space-y-3 border-l-2 border-slate-100 pl-5">
              {p.milestones.map((m) => (
                <li key={m.contest_id} className="relative">
                  <span className="absolute -left-[27px] top-1.5 h-3 w-3 rounded-full border-2 border-surface" style={{ background: rankFor(m.projected_rating).color }} />
                  <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                    <span className="text-sm font-medium text-slate-800">{m.name}</span>
                    <span className="font-mono text-sm font-semibold"><RatingText rating={m.projected_rating} /></span>
                  </div>
                  <div className="text-xs text-slate-500">{when(m.start)}</div>
                </li>
              ))}
            </ol>
          )}
        </Card>

        <Card title="Weekly practice targets">
          <ul className="space-y-2.5">
            {p.weekly_targets.map((w) => (
              <li key={w.label} className="flex items-center justify-between gap-3 text-sm">
                <span className="text-slate-700">{w.label}</span>
                <span className="grid h-7 min-w-7 place-items-center rounded-lg bg-indigo-50 px-1.5 font-mono text-xs font-semibold text-indigo-700">{w.count}</span>
              </li>
            ))}
          </ul>
        </Card>
        <Card title="Contest checklist" className="lg:col-span-2">
          <ul className="space-y-2">
            {p.checklist.map((c) => <li key={c} className="flex gap-2.5 text-sm text-slate-700"><CheckSquare className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />{c}</li>)}
          </ul>
        </Card>
      </div>

      <Card className="mt-5" padded={false} title="Upcoming Codeforces contests"
        subtitle={notifyState === "denied" ? "Browser notifications are blocked, so use Google Calendar or .ics for reminders." :
          "Reminders notify you in this browser while CP Coach is open. For a reminder that always fires, add it to your calendar."}>
        {d.upcoming.length === 0 ? <Empty title="No upcoming contests listed">Codeforces usually announces rounds a week or two ahead.</Empty> : (
          <ul className="divide-y divide-slate-100">
            {d.upcoming.map((c) => <ContestRow key={c.id} c={c} handle={handle} onChange={() => void data.reload(true)} />)}
          </ul>
        )}
      </Card>
    </div>
  );
}
