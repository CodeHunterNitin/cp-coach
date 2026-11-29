import { Check, SkipForward, Sparkles, GraduationCap, Swords, RotateCcw } from "lucide-react";
import type { Recommendation } from "../api";
import { Difficulty, ExtLink, ResourceLink, SourceBadge, Tags, cx } from "./ui";
import { ProblemTools } from "./ProblemTools";

const KIND: Record<Recommendation["kind"], { label: string; icon: typeof Check; cls: string }> = {
  cses: { label: "Learn", icon: GraduationCap, cls: "text-orange-700 bg-orange-50" },
  learn: { label: "Learn", icon: GraduationCap, cls: "text-orange-700 bg-orange-50" },
  cf: { label: "Practise", icon: Swords, cls: "text-blue-700 bg-blue-50" },
  apply: { label: "Apply", icon: Swords, cls: "text-blue-700 bg-blue-50" },
  stretch: { label: "Stretch", icon: Sparkles, cls: "text-violet-700 bg-violet-50" },
  upsolve: { label: "Upsolve", icon: RotateCcw, cls: "text-slate-700 bg-slate-100" },
};

export function ProblemCard({ rec, handle, index, onSkip, onToggleSolved, busy, compact = false }: {
  rec: Recommendation; handle: string; index?: number; busy?: boolean; compact?: boolean;
  onSkip?: () => void; onToggleSolved?: (solved: boolean) => void;
}) {
  const p = rec.problem;
  const k = KIND[rec.kind];
  const Icon = k.icon;
  return (
    <article className={cx(
      "group relative flex gap-4 rounded-2xl border bg-surface p-4 shadow-[0_1px_2px_rgba(15,23,42,0.04)] transition hover:shadow-md sm:p-5",
      p.solved_by_me ? "border-emerald-200 bg-emerald-50/30" : "border-slate-200/80",
    )}>
      {index != null && (
        <div className={cx(
          "hidden h-9 w-9 shrink-0 place-items-center rounded-full text-sm font-bold sm:grid",
          p.solved_by_me ? "bg-emerald-500 text-white" : "bg-slate-100 text-slate-500",
        )}>
          {p.solved_by_me ? <Check className="h-4 w-4" strokeWidth={3} /> : index}
        </div>
      )}
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <SourceBadge source={p.source} />
          <span className={cx("inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-semibold", k.cls)}>
            <Icon className="h-3 w-3" /> {k.label}
          </span>
          {p.section && <span className="text-xs text-slate-400">{p.section}</span>}
          <span className="ml-auto"><Difficulty p={p} /></span>
        </div>
        <ExtLink href={p.url} icon className={cx("mt-2 text-[17px] font-semibold text-slate-900", p.solved_by_me && "text-slate-500 line-through decoration-emerald-500/60")}>
          {p.title}
        </ExtLink>
        <div className="mt-2"><Tags tags={p.tags} handle={handle} /></div>
        {!compact && <p className="mt-3 text-sm leading-relaxed text-slate-600">{rec.reason}</p>}
        <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
          <ResourceLink name={rec.resource_name} url={rec.resource_url} />
          <div className="ml-auto flex items-center gap-2">
            {p.source === "cses" && onToggleSolved && (
              <button onClick={() => onToggleSolved(!p.solved_by_me)} disabled={busy}
                className={cx(
                  "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition disabled:opacity-50",
                  p.solved_by_me ? "bg-emerald-600 text-white hover:bg-emerald-500" : "border border-slate-200 text-slate-700 hover:bg-slate-50",
                )}>
                <Check className="h-4 w-4" /> {p.solved_by_me ? "Solved" : "Mark solved"}
              </button>
            )}
            {p.source === "codeforces" && p.solved_by_me && (
              <span className="inline-flex items-center gap-1 text-sm font-medium text-emerald-700"><Check className="h-4 w-4" /> Solved</span>
            )}
            {onSkip && !p.solved_by_me && (
              <button onClick={onSkip} disabled={busy} title="Swap this problem for another one"
                className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium text-slate-500 transition hover:bg-slate-100 hover:text-slate-800 disabled:opacity-50">
                <SkipForward className="h-4 w-4" /> Skip
              </button>
            )}
          </div>
        </div>
        <ProblemTools p={p} handle={handle} className="mt-3 border-t border-slate-100 pt-2.5" />
      </div>
    </article>
  );
}
