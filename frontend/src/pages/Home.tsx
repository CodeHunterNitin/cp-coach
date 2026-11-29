import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, BookOpenCheck, Flame, ListOrdered, Radar, Target } from "lucide-react";
import { Logo } from "../App";
import { ThemeButton } from "../components/Settings";

const LAST = "cpcoach:lastHandle";
function readLast(): string {
  try { return localStorage.getItem(LAST) ?? ""; } catch { return ""; }
}

const FEATURES = [
  { icon: Radar, title: "Weakness analysis", text: "Every Codeforces tag gets a score from your solve share, failure rate, difficulty and how recently you practised it." },
  { icon: Target, title: "A daily set of 5", text: "2 CSES problems to learn the technique, 2 Codeforces problems to apply it, and 1 stretch problem." },
  { icon: ListOrdered, title: "Rating ladders", text: "The most-solved Codeforces problems at every rating from 800 to 3500, with your progress on each rung." },
  { icon: BookOpenCheck, title: "CSES tracker", text: "All 400 CSES problems with estimated ratings. Tick what you've solved and it feeds your analysis." },
  { icon: Flame, title: "Streaks and trends", text: "A solve heatmap, weekly volume across both sites, and how each weakness score moves over time." },
];

export default function Home() {
  const [handle, setHandle] = useState(readLast());
  const nav = useNavigate();
  const go = (h: string) => {
    h = h.trim();
    if (!h) return;
    try { localStorage.setItem(LAST, h); } catch { /* storage unavailable */ }
    nav(`/u/${encodeURIComponent(h)}`);
  };
  const submit = (e: FormEvent) => { e.preventDefault(); go(handle); };

  return (
    <div className="relative min-h-screen overflow-hidden bg-surface">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-[520px] bg-[radial-gradient(60%_60%_at_50%_0%,var(--color-indigo-100)_0%,transparent_100%)]" />
      <div className="pointer-events-none absolute inset-0 bg-[linear-gradient(to_right,var(--color-slate-100)_1px,transparent_1px),linear-gradient(to_bottom,var(--color-slate-100)_1px,transparent_1px)] bg-[size:48px_48px] [mask-image:radial-gradient(ellipse_at_top,black_20%,transparent_70%)]" />

      <header className="relative mx-auto flex max-w-6xl items-center justify-between px-4 py-5 sm:px-6">
        <Logo />
        <div className="flex items-center gap-4">
          <a href="https://codeforces.com" target="_blank" rel="noreferrer" className="text-sm font-medium text-slate-500 hover:text-slate-900">Codeforces ↗</a>
          <ThemeButton />
        </div>
      </header>

      <main className="relative mx-auto max-w-6xl px-4 pb-20 sm:px-6">
        <section className="mx-auto max-w-2xl pt-10 text-center sm:pt-16">
          <span className="inline-flex items-center gap-2 rounded-full border border-indigo-100 bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
            Codeforces + CSES, one practice plan
          </span>
          <h1 className="mt-5 text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl">
            Practise what you're <span className="bg-gradient-to-r from-indigo-600 to-violet-600 bg-clip-text text-transparent">actually weak at</span>
          </h1>
          <p className="mx-auto mt-4 max-w-xl text-base text-slate-600 sm:text-lg">
            CP Coach reads your Codeforces history, finds the topics holding your rating back, and builds a daily plan:
            learn the technique on CSES, then prove it on Codeforces.
          </p>

          <form onSubmit={submit} className="mx-auto mt-8 flex max-w-lg flex-col gap-2 rounded-2xl border border-slate-200 bg-surface p-2 shadow-lg shadow-indigo-100/50 sm:flex-row">
            <input
              autoFocus value={handle} onChange={(e) => setHandle(e.target.value)} placeholder="Your Codeforces handle"
              autoCapitalize="off" autoCorrect="off" spellCheck={false}
              className="min-w-0 flex-1 rounded-xl px-4 py-3 text-base outline-none placeholder:text-slate-400"
            />
            <button className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-6 py-3 font-semibold text-white transition hover:bg-indigo-500">
              Analyse my profile <ArrowRight className="h-4 w-4" />
            </button>
          </form>
          <div className="mt-3 flex flex-wrap items-center justify-center gap-2 text-xs text-slate-500">
            Try:
            {["tourist", "jiangly", "Benq"].map((h) => (
              <button key={h} onClick={() => go(h)} className="rounded-full border border-slate-200 bg-surface px-2.5 py-1 font-mono text-slate-600 hover:border-indigo-200 hover:text-indigo-700">{h}</button>
            ))}
            <span className="hidden sm:inline">· No login, public Codeforces data only</span>
          </div>
        </section>

        <section className="mt-20 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {FEATURES.map(({ icon: Icon, title, text }) => (
            <div key={title} className="rounded-2xl border border-slate-200 bg-surface/80 p-5 backdrop-blur">
              <div className="grid h-10 w-10 place-items-center rounded-xl bg-indigo-50 text-indigo-600"><Icon className="h-5 w-5" /></div>
              <h3 className="mt-4 font-semibold text-slate-900">{title}</h3>
              <p className="mt-1 text-sm leading-relaxed text-slate-500">{text}</p>
            </div>
          ))}
        </section>
      </main>
    </div>
  );
}
