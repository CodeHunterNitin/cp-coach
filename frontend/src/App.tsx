import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, Route, Routes, useLocation, useParams } from "react-router-dom";
import {
  BarChart3, BookOpenCheck, BrainCircuit, CalendarClock, FileBarChart, Flame, GraduationCap, LayoutDashboard, ListOrdered, LogOut,
  NotebookPen, RefreshCw, RotateCcw, Target, Trophy,
  type LucideIcon,
} from "lucide-react";
import { api, useApi } from "./api";
import { rankFor } from "./rank";
import { cx, RatingText } from "./components/ui";
import { SettingsButton, useContestReminders } from "./components/Settings";
import { useDark } from "./prefs";
import Review from "./pages/Review";
import Notes from "./pages/Notes";
import Report from "./pages/Report";
import Contests from "./pages/Contests";
import Guides from "./pages/Guides";
import Home from "./pages/Home";
import Dashboard from "./pages/Dashboard";
import Practice from "./pages/Practice";
import Ladder from "./pages/Ladder";
import Topics from "./pages/Topics";
import Cses from "./pages/Cses";
import Upsolve from "./pages/Upsolve";
import ProgressPage from "./pages/Progress";

type NavItem = { path: string; label: string; icon: LucideIcon };
const NAV_GROUPS: { name: string; items: NavItem[] }[] = [
  { name: "Practice", items: [
    { path: "", label: "Dashboard", icon: LayoutDashboard },
    { path: "practice", label: "Today's practice", icon: Target },
    { path: "review", label: "Review", icon: BrainCircuit },
    { path: "ladder", label: "CF Ladder", icon: ListOrdered },
    { path: "upsolve", label: "Upsolve", icon: RotateCcw },
  ] },
  { name: "Learn", items: [
    { path: "topics", label: "Topics", icon: BarChart3 },
    { path: "guides", label: "Topic guides", icon: GraduationCap },
    { path: "cses", label: "CSES tracker", icon: BookOpenCheck },
    { path: "notes", label: "Notes", icon: NotebookPen },
  ] },
  { name: "Track", items: [
    { path: "report", label: "Weekly report", icon: FileBarChart },
    { path: "contests", label: "Contests & plan", icon: CalendarClock },
    { path: "progress", label: "Progress", icon: Flame },
  ] },
];
const NAV = NAV_GROUPS.flatMap((g) => g.items);

export function Logo({ small = false }: { small?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2">
      <span className={cx("grid place-items-center rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow-sm", small ? "h-7 w-7" : "h-8 w-8")}>
        <Trophy className={small ? "h-3.5 w-3.5" : "h-4 w-4"} strokeWidth={2.5} />
      </span>
      <span className="text-[17px] font-extrabold tracking-tight text-slate-900">CP<span className="text-indigo-600">Coach</span></span>
    </span>
  );
}

function UserCard({ handle, onSync, syncing }: { handle: string; onSync: () => void; syncing: boolean }) {
  const profile = useApi(() => api.profile(handle), [handle]);
  const p = profile.data;
  const rank = rankFor(p?.rating);
  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50/80 p-3">
      <div className="flex items-center gap-2.5">
        <div className="grid h-9 w-9 shrink-0 place-items-center rounded-full text-sm font-bold text-white" style={{ background: rank.color }}>
          {handle.slice(0, 1).toUpperCase()}
        </div>
        <div className="min-w-0">
          <div className="truncate text-sm font-semibold" style={{ color: p ? rank.color : undefined }}>{p?.handle ?? handle}</div>
          <div className="text-xs text-slate-500">{p ? <><RatingText rating={p.rating} className="font-semibold" /> · {p.rating ? rank.name : "unrated"}</> : "loading…"}</div>
        </div>
      </div>
      <div className="mt-3 flex gap-1.5">
        <button onClick={onSync} disabled={syncing}
          className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-slate-200 bg-surface px-2 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60">
          <RefreshCw className={cx("h-3.5 w-3.5", syncing && "animate-spin")} /> {syncing ? "Syncing" : "Sync CF"}
        </button>
        <SettingsButton up />
        <Link to="/" title="Switch handle" className="grid h-8 w-8 place-items-center rounded-lg border border-slate-200 bg-surface text-slate-500 hover:bg-slate-50">
          <LogOut className="h-3.5 w-3.5" />
        </Link>
      </div>
    </div>
  );
}

function Shell() {
  const { handle = "" } = useParams();
  const [syncing, setSyncing] = useState(false);
  const [toast, setToast] = useState<{ ok: boolean; text: string } | null>(null);
  const [version, setVersion] = useState(0);
  const loc = useLocation();
  useContestReminders(handle);
  const review = useApi(() => api.review(handle), [handle, loc.pathname]);
  const due = review.data?.due.length ?? 0;

  useEffect(() => { window.scrollTo(0, 0); }, [loc.pathname]);
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 4000);
    return () => clearTimeout(t);
  }, [toast]);

  const sync = async () => {
    setSyncing(true);
    try {
      const r = await api.refresh(handle);
      setToast({ ok: true, text: `Synced ${r.submissions.toLocaleString()} submissions from Codeforces` });
      setVersion((v) => v + 1);
    } catch (e) {
      setToast({ ok: false, text: e instanceof Error ? e.message : String(e) });
    } finally {
      setSyncing(false);
    }
  };

  const link = (path: string) => `/u/${encodeURIComponent(handle)}/${path}`;

  return (
    <div className="min-h-screen lg:pl-64">
      {/* desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-64 flex-col border-r border-slate-200 bg-surface px-4 py-5 lg:flex">
        <Link to="/" className="px-2"><Logo /></Link>
        <nav className="mt-6 flex-1 space-y-4 overflow-y-auto">
          {NAV_GROUPS.map((g) => (
            <div key={g.name}>
              <div className="mb-1 px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">{g.name}</div>
              <div className="space-y-0.5">
                {g.items.map(({ path, label, icon: Icon }) => (
                  <NavLink key={path} end={path === ""} to={link(path)}
                    className={({ isActive }) => cx(
                      "flex items-center gap-3 rounded-lg px-3 py-[7px] text-sm font-medium transition",
                      isActive ? "bg-indigo-50 text-indigo-700" : "text-slate-600 hover:bg-slate-50 hover:text-slate-900",
                    )}>
                    <Icon className="h-[18px] w-[18px]" /> <span className="flex-1">{label}</span>
                    {path === "review" && due > 0 && <span className="rounded-full bg-amber-500 px-1.5 text-[11px] font-semibold leading-5 text-white">{due}</span>}
                  </NavLink>
                ))}
              </div>
            </div>
          ))}
        </nav>
        <UserCard handle={handle} onSync={sync} syncing={syncing} />
      </aside>

      {/* mobile top bar */}
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-surface/90 backdrop-blur lg:hidden">
        <div className="flex items-center justify-between px-4 py-2.5">
          <Link to="/"><Logo small /></Link>
          <div className="flex items-center gap-2">
            <span className="max-w-[110px] truncate font-mono text-xs text-slate-600">{handle}</span>
            <button onClick={sync} disabled={syncing} className="grid h-8 w-8 place-items-center rounded-lg border border-slate-200 text-slate-600" aria-label="Sync Codeforces">
              <RefreshCw className={cx("h-4 w-4", syncing && "animate-spin")} />
            </button>
            <SettingsButton />
          </div>
        </div>
        <nav className="scroll-thin flex gap-1 overflow-x-auto px-3 pb-2">
          {NAV.map(({ path, label, icon: Icon }) => (
            <NavLink key={path} end={path === ""} to={link(path)}
              className={({ isActive }) => cx(
                "flex shrink-0 items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium",
                isActive ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-600",
              )}>
              <Icon className="h-3.5 w-3.5" /> {label}
              {path === "review" && due > 0 && <span className="rounded-full bg-amber-500 px-1.5 text-[10px] font-semibold text-white">{due}</span>}
            </NavLink>
          ))}
        </nav>
      </header>

      <main key={version} className="fade-in mx-auto max-w-6xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
        <Outlet />
      </main>

      {toast && (
        <div className={cx(
          "fade-in fixed bottom-5 left-1/2 z-30 -translate-x-1/2 rounded-xl px-4 py-2.5 text-sm font-medium text-white shadow-lg",
          toast.ok ? "bg-[#0f172a] ring-1 ring-white/10" : "bg-rose-600",
        )}>
          {toast.text}
        </div>
      )}
    </div>
  );
}

export default function App() {
  // Remount on theme change so inline colours (rank colours, charts) are recomputed everywhere.
  const dark = useDark();
  return (
    <Routes key={dark ? "dark" : "light"}>
      <Route path="/" element={<Home />} />
      <Route path="/u/:handle" element={<Shell />}>
        <Route index element={<Dashboard />} />
        <Route path="practice" element={<Practice />} />
        <Route path="ladder" element={<Ladder />} />
        <Route path="topics" element={<Topics />} />
        <Route path="cses" element={<Cses />} />
        <Route path="upsolve" element={<Upsolve />} />
        <Route path="progress" element={<ProgressPage />} />
        <Route path="review" element={<Review />} />
        <Route path="notes" element={<Notes />} />
        <Route path="report" element={<Report />} />
        <Route path="contests" element={<Contests />} />
        <Route path="guides" element={<Guides />} />
      </Route>
    </Routes>
  );
}
