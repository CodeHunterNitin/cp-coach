import { useState } from "react";
import { useParams } from "react-router-dom";
import { BrainCircuit, CalendarClock, PartyPopper, Trash2 } from "lucide-react";
import { api, useApi, type Grade, type ReviewCard } from "../api";
import { ProblemTools } from "../components/ProblemTools";
import { Card, Difficulty, Empty, ErrorBox, ExtLink, Loading, PageHeader, SourceBadge, Stat, Tags, cx } from "../components/ui";

const GRADES: { g: Grade; label: string; sub: string; cls: string }[] = [
  { g: "again", label: "Again", sub: "couldn't solve", cls: "border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100" },
  { g: "hard", label: "Hard", sub: "solved, struggled", cls: "border-amber-200 bg-amber-50 text-amber-700 hover:bg-amber-100" },
  { g: "good", label: "Good", sub: "solved", cls: "border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100" },
  { g: "easy", label: "Easy", sub: "instant", cls: "border-sky-200 bg-sky-50 text-sky-700 hover:bg-sky-100" },
];

const fmtDay = (d: string) => new Date(d + "T00:00:00").toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
const inDays = (d: string) => {
  const n = Math.round((new Date(d + "T00:00:00").getTime() - new Date(new Date().toDateString()).getTime()) / 86400000);
  return n <= 0 ? "today" : n === 1 ? "tomorrow" : `in ${n} days`;
};

function DueCard({ c, handle, busy, onGrade, onRemove }: {
  c: ReviewCard; handle: string; busy: boolean; onGrade: (g: Grade) => void; onRemove: () => void;
}) {
  const p = { source: c.source, id: c.problem_id, title: c.title, url: c.url, rating: c.rating, tags: c.tags };
  return (
    <article className="rounded-2xl border border-slate-200/80 bg-surface p-4 shadow-[0_1px_2px_rgba(15,23,42,0.04)] sm:p-5">
      <div className="flex flex-wrap items-center gap-2">
        <SourceBadge source={c.source} />
        <span className="font-mono text-xs text-slate-400">{c.problem_id}</span>
        <span className="text-xs text-slate-500">
          {c.reps === 0 ? "First review" : `Review ${c.reps + 1}`} · every {c.interval_days} day{c.interval_days === 1 ? "" : "s"}
          {c.lapses > 0 && ` · forgot ${c.lapses}×`}
        </span>
        <span className="ml-auto"><Difficulty rating={c.rating} /></span>
      </div>
      <ExtLink href={c.url} icon className="mt-2 text-[17px] font-semibold text-slate-900">{c.title}</ExtLink>
      <div className="mt-2"><Tags tags={c.tags} handle={handle} /></div>
      <p className="mt-3 text-sm text-slate-600">Re-solve it from scratch without looking at your old code, then rate how it went.</p>
      <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {GRADES.map(({ g, label, sub, cls }) => (
          <button key={g} type="button" disabled={busy} onClick={() => onGrade(g)}
            className={cx("rounded-xl border px-3 py-2 text-left transition disabled:opacity-50", cls)}>
            <div className="text-sm font-semibold">{label}</div>
            <div className="text-[11px] opacity-80">{sub}</div>
          </button>
        ))}
      </div>
      <div className="mt-3 flex items-start gap-2 border-t border-slate-100 pt-2.5">
        <ProblemTools p={p} handle={handle} className="flex-1" />
        <button type="button" onClick={onRemove} disabled={busy} title="Remove from deck"
          className="grid h-8 w-8 shrink-0 place-items-center rounded-lg text-slate-400 hover:bg-rose-50 hover:text-rose-600"><Trash2 className="h-4 w-4" /></button>
      </div>
    </article>
  );
}

export default function Review() {
  const { handle = "" } = useParams();
  const review = useApi(() => api.review(handle), [handle]);
  const [busy, setBusy] = useState<string | null>(null);
  const [last, setLast] = useState<string | null>(null);

  if (review.error) return <ErrorBox error={review.error} />;
  if (!review.data) return <Loading what="Loading your review deck" />;
  const d = review.data;

  const act = async (c: ReviewCard, fn: () => Promise<unknown>, msg: (r: unknown) => string) => {
    setBusy(c.problem_id);
    try { const r = await fn(); setLast(msg(r)); await review.reload(true); } finally { setBusy(null); }
  };

  return (
    <div>
      <PageHeader title="Spaced repetition" subtitle="Re-solve problems just before you'd forget them. Solved daily problems join the deck automatically; add any other with “Review later”." />
      <div className="mb-6 grid grid-cols-2 gap-4 sm:grid-cols-3 [&>*:last-child]:col-span-2 sm:[&>*:last-child]:col-span-1">
        <Stat label="Due now" value={d.due.length} icon={<BrainCircuit className="h-5 w-5" />} accent={d.due.length ? "amber" : "emerald"} />
        <Stat label="Reviewed today" value={d.reviewed_today} icon={<PartyPopper className="h-5 w-5" />} accent="emerald" />
        <Stat label="In your deck" value={d.total} icon={<CalendarClock className="h-5 w-5" />} accent="indigo" />
      </div>
      {last && <div className="fade-in mb-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">{last}</div>}

      {d.due.length === 0 ? (
        <Card><Empty icon={<PartyPopper className="h-5 w-5" />} title={d.total ? "Nothing due. You're up to date." : "Your deck is empty"}>
          {d.total ? "Come back when the next card is due." : "Solve today's practice problems, or press “Review later” on any problem."}
        </Empty></Card>
      ) : (
        <div className="space-y-3">
          {d.due.map((c) => (
            <DueCard key={c.source + c.problem_id} c={c} handle={handle} busy={busy === c.problem_id}
              onGrade={(g) => act(c, () => api.gradeReview(handle, c.source, c.problem_id, g),
                (r) => `${c.title}: next review ${inDays((r as ReviewCard).due)} (${fmtDay((r as ReviewCard).due)}).`)}
              onRemove={() => act(c, () => api.removeReview(handle, c.source, c.problem_id), () => `Removed ${c.title} from your deck.`)} />
          ))}
        </div>
      )}

      {d.upcoming.length > 0 && (
        <Card className="mt-8" title="Coming up" subtitle="The next cards in your deck" padded={false}>
          <ul className="divide-y divide-slate-100">
            {d.upcoming.map((c) => (
              <li key={c.source + c.problem_id} className="flex items-center gap-3 px-5 py-2.5 text-sm">
                <SourceBadge source={c.source} />
                <ExtLink href={c.url} className="min-w-0 flex-1 truncate font-medium text-slate-800">{c.title}</ExtLink>
                <Difficulty rating={c.rating} />
                <span className="w-28 shrink-0 text-right text-xs text-slate-500" title={fmtDay(c.due)}>{inDays(c.due)}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
