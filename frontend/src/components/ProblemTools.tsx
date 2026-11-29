// Per-question tools: expected time (hideable), 3 progressive hints, notes, add to review, show solution.
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import {
  BookMarked, Check, Clock, EyeOff, Lightbulb, NotebookPen, Repeat2, ScrollText, Wrench, X,
} from "lucide-react";
import { api, useApi, type Source } from "../api";
import { expectedMinutes, fmtMinutes, problemKey, toggleHiddenTime, usePrefs } from "../prefs";
import { Difficulty, ExtLink, SourceBadge, Tags, cx } from "./ui";

export interface ToolProblem { source: Source; id: string; title: string; url: string; rating: number | null; tags: string[]; rating_is_estimate?: boolean }

export function solutionUrl(p: ToolProblem) {
  const q = p.source === "codeforces" ? `codeforces ${p.id} ${p.title} editorial` : `CSES ${p.title} solution usaco.guide`;
  return "https://www.google.com/search?q=" + encodeURIComponent(q).replace(/%20/g, "+");
}

function useMyRating(handle: string) {
  const prof = useApi(() => api.profile(handle), [handle]);
  return prof.data?.rating ?? null;
}

const btn = "inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition disabled:opacity-50";
const idle = "text-slate-600 hover:bg-slate-100 hover:text-slate-900";
const on = "bg-indigo-50 text-indigo-700";

export function TimeChip({ p, handle }: { p: ToolProblem; handle: string }) {
  const prefs = usePrefs();
  const rating = useMyRating(handle);
  const [peek, setPeek] = useState(false);
  const key = problemKey(p.source, p.id);
  const mins = expectedMinutes(p.rating, rating);
  if (mins == null) return null;
  const hiddenHere = prefs.hiddenTime.includes(key);
  const hidden = (prefs.hideTime && !peek) || hiddenHere;
  if (hidden) {
    return (
      <button type="button" className={cx(btn, idle)} title="Show the expected time for this problem"
        onClick={() => (hiddenHere ? toggleHiddenTime(key) : setPeek(true))}>
        <Clock className="h-3.5 w-3.5" /> Show time
      </button>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-lg bg-slate-100 py-1 pl-2.5 pr-1 text-xs font-medium text-slate-700"
      title="Rough time to solve at your rating: about 20 minutes at your level, doubling every 250 rating points above it">
      <Clock className="h-3.5 w-3.5 text-slate-500" /> ~{fmtMinutes(mins)}
      <button type="button" onClick={() => (peek ? setPeek(false) : toggleHiddenTime(key))} title="Hide the time for this problem"
        className="ml-0.5 grid h-5 w-5 place-items-center rounded text-slate-400 hover:bg-slate-200 hover:text-slate-700">
        <EyeOff className="h-3 w-3" />
      </button>
    </span>
  );
}

function HintsPanel({ p, handle }: { p: ToolProblem; handle: string }) {
  const hints = useApi(() => api.hints(p.source, p.id, handle), [p.source, p.id, handle]);
  const [shown, setShown] = useState(1);
  if (hints.error) return <p className="text-sm text-rose-600">{hints.error.message}</p>;
  if (!hints.data) return <p className="text-sm text-slate-500">Loading hints…</p>;
  const list = hints.data.hints;
  return (
    <div>
      <ol className="space-y-2">
        {list.slice(0, shown).map((h, i) => (
          <li key={i} className="fade-in flex gap-2.5 text-sm leading-relaxed text-slate-700">
            <span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-amber-100 text-[11px] font-bold text-amber-700">{i + 1}</span>
            <span>{h}</span>
          </li>
        ))}
      </ol>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        {shown < list.length ? (
          <button type="button" onClick={() => setShown((n) => n + 1)} className={cx(btn, "border border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100")}>
            <Lightbulb className="h-3.5 w-3.5" /> Show hint {shown + 1} of {list.length}
          </button>
        ) : (
          <span className="text-xs text-slate-500">That's all three. Still stuck? Try the solution after another 15 minutes.</span>
        )}
        <span className="text-[11px] text-slate-400">{hints.data.note}</span>
      </div>
    </div>
  );
}

function NotesPanel({ p, handle }: { p: ToolProblem; handle: string }) {
  const notes = useApi(() => api.notes(handle), [handle]);
  const existing = notes.data?.notes.find((n) => n.source === p.source && n.problem_id === p.id);
  const [text, setText] = useState<string | null>(null);
  const [state, setState] = useState<"idle" | "saving" | "saved" | "error">("idle");
  const value = text ?? existing?.text ?? "";
  const save = async () => {
    setState("saving");
    try {
      await api.saveNote(handle, { source: p.source, problemId: p.id, title: p.title, url: p.url, text: value });
      setState("saved");
    } catch {
      setState("error");
    }
  };
  if (!notes.data && !notes.error) return <p className="text-sm text-slate-500">Loading note…</p>;
  return (
    <div>
      <textarea value={value} onChange={(e) => { setText(e.target.value); setState("idle"); }} rows={4} maxLength={20000}
        placeholder="Key idea, the bug you hit, the trick to remember…"
        className="w-full resize-y rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-800 outline-none placeholder:text-slate-400 focus:border-indigo-300 focus:ring-2 focus:ring-indigo-100" />
      <div className="mt-2 flex items-center gap-3">
        <button type="button" onClick={save} disabled={state === "saving" || (text === null)}
          className={cx(btn, "bg-indigo-600 text-white hover:bg-indigo-500")}>
          {state === "saving" ? "Saving…" : "Save note"}
        </button>
        {state === "saved" && <span className="inline-flex items-center gap-1 text-xs text-emerald-700"><Check className="h-3.5 w-3.5" /> {value.trim() ? "Saved" : "Deleted"}</span>}
        {state === "error" && <span className="text-xs text-rose-600">Couldn't save. Try again.</span>}
        <span className="ml-auto text-[11px] text-slate-400">Clear the text and save to delete</span>
      </div>
    </div>
  );
}

function SolutionPanel({ p, onClose }: { p: ToolProblem; onClose: () => void }) {
  return (
    <div className="flex flex-wrap items-center gap-3 text-sm text-slate-700">
      <span>Reading the solution ends this attempt. Tried all three hints?</span>
      <a href={solutionUrl(p)} target="_blank" rel="noreferrer" onClick={onClose}
        className={cx(btn, "bg-slate-800 text-slate-50 hover:bg-slate-700")}>
        <ScrollText className="h-3.5 w-3.5" /> Open {p.source === "codeforces" ? "editorial" : "solutions"}
      </a>
      <button type="button" onClick={onClose} className={cx(btn, idle)}>Not yet</button>
    </div>
  );
}

type Panel = "hints" | "notes" | "solution" | null;

export function ProblemTools({ p, handle, initial = null, className = "" }: { p: ToolProblem; handle: string; initial?: Panel; className?: string }) {
  const [panel, setPanel] = useState<Panel>(initial);
  const notes = useApi(() => api.notes(handle), [handle]);
  const hasNote = !!notes.data?.notes.some((n) => n.source === p.source && n.problem_id === p.id);
  const [review, setReview] = useState<"idle" | "busy" | string>("idle");
  const toggle = (x: Panel) => setPanel((cur) => (cur === x ? null : x));

  const addReview = async () => {
    setReview("busy");
    try {
      const r = await api.addReview(handle, p.source, p.id);
      setReview(r.message === "added" ? "Added to review" : "Already in review");
    } catch {
      setReview("Couldn't add");
    }
  };

  return (
    <div className={className}>
      <div className="flex flex-wrap items-center gap-1">
        <TimeChip p={p} handle={handle} />
        <button type="button" onClick={() => toggle("hints")} className={cx(btn, panel === "hints" ? on : idle)}>
          <Lightbulb className="h-3.5 w-3.5" /> Hints
        </button>
        <button type="button" onClick={() => toggle("notes")} className={cx(btn, panel === "notes" ? on : idle)}>
          <NotebookPen className="h-3.5 w-3.5" /> Note
          {hasNote && <span className="h-1.5 w-1.5 rounded-full bg-indigo-500" title="You have a note on this problem" />}
        </button>
        <button type="button" onClick={addReview} disabled={review !== "idle"} className={cx(btn, review !== "idle" && review !== "busy" ? "text-emerald-700" : idle)}
          title="Add to your spaced-repetition deck so you re-solve it later">
          {review !== "idle" && review !== "busy" ? <Check className="h-3.5 w-3.5" /> : <Repeat2 className="h-3.5 w-3.5" />}
          {review === "idle" ? "Review later" : review === "busy" ? "Adding…" : review}
        </button>
        <button type="button" onClick={() => toggle("solution")} className={cx(btn, panel === "solution" ? on : idle)}>
          <BookMarked className="h-3.5 w-3.5" /> Solution
        </button>
      </div>
      {panel && (
        <div className="fade-in mt-2 rounded-xl border border-slate-200 bg-slate-50/70 p-3.5">
          {panel === "hints" && <HintsPanel p={p} handle={handle} />}
          {panel === "notes" && <NotesPanel p={p} handle={handle} />}
          {panel === "solution" && <SolutionPanel p={p} onClose={() => setPanel(null)} />}
        </div>
      )}
    </div>
  );
}

/** A compact button for table rows that opens the tools in a sheet. */
export function ToolsButton({ p, handle }: { p: ToolProblem; handle: string }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} title="Hints, time, notes, review and solution"
        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2 py-1 text-xs font-medium text-slate-600 transition hover:border-indigo-200 hover:bg-indigo-50 hover:text-indigo-700">
        <Wrench className="h-3.5 w-3.5" /> Tools
      </button>
      {open && <ProblemSheet p={p} handle={handle} onClose={() => setOpen(false)} />}
    </>
  );
}

export function ProblemSheet({ p, handle, onClose, initial = "hints" }: { p: ToolProblem; handle: string; onClose: () => void; initial?: Panel }) {
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => { window.removeEventListener("keydown", k); document.body.style.overflow = prev; };
  }, [onClose]);
  return createPortal(
    <div className="fixed inset-0 z-40 flex items-end justify-center bg-slate-950/40 backdrop-blur-[2px] sm:items-center sm:p-6" onClick={onClose}>
      <div role="dialog" aria-modal="true" aria-label={p.title} onClick={(e) => e.stopPropagation()}
        className="fade-in max-h-[85vh] w-full overflow-y-auto rounded-t-2xl border border-slate-200 bg-surface p-5 shadow-2xl sm:max-w-xl sm:rounded-2xl">
        <div className="flex items-start gap-3">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2"><SourceBadge source={p.source} />{p.rating != null && <Difficulty rating={p.rating} />}<span className="font-mono text-xs text-slate-400">{p.id}</span></div>
            <ExtLink href={p.url} icon className="mt-1.5 text-lg font-semibold text-slate-900">{p.title}</ExtLink>
            <div className="mt-2"><Tags tags={p.tags} handle={handle} max={6} /></div>
          </div>
          <button type="button" onClick={onClose} aria-label="Close" className="grid h-8 w-8 place-items-center rounded-lg text-slate-500 hover:bg-slate-100"><X className="h-4 w-4" /></button>
        </div>
        <ProblemTools p={p} handle={handle} initial={initial} className="mt-4" />
      </div>
    </div>,
    document.body,
  );
}

