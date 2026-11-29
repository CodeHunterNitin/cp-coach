import { useState, type FormEvent } from "react";
import { useParams } from "react-router-dom";
import { ChevronDown, Download, EyeOff, RefreshCw, Search } from "lucide-react";
import { api, useApi } from "../api";
import { ToolsButton } from "../components/ProblemTools";
import { usePrefs } from "../prefs";
import { Button, Card, Difficulty, ErrorBox, ExtLink, Loading, PageHeader, ProgressBar, cx } from "../components/ui";

export default function Cses() {
  const { handle = "" } = useParams();
  const list = useApi(() => api.cses(handle), [handle]);
  const [hideSolved, setHideSolved] = useState(false);
  const { hideTags } = usePrefs();
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<Record<string, boolean>>({ "Introductory Problems": true });
  const [csesId, setCsesId] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  if (list.error) return <ErrorBox error={list.error} />;
  if (!list.data) return <Loading what="Loading the CSES problem set" />;
  const data = list.data;

  const toggle = async (id: string, solved: boolean) => {
    list.setData({
      ...data,
      sections: data.sections.map((s) => ({
        ...s,
        solved: s.solved + (s.problems.some((p) => p.id === id) ? (solved ? 1 : -1) : 0),
        problems: s.problems.map((p) => (p.id === id ? { ...p, solved_by_me: solved } : p)),
      })),
    });
    try { await api.markCses(handle, id, solved); } catch { void list.reload(true); }
  };

  const doImport = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await api.importCses(handle, csesId.trim());
      setMsg({ ok: r.readable, text: r.message });
      if (r.readable) await list.reload(true);
    } catch (err) {
      setMsg({ ok: false, text: err instanceof Error ? err.message : String(err) });
    } finally { setBusy(false); }
  };

  const refresh = async () => {
    try { const r = await api.refreshCses(); setMsg({ ok: true, text: `${r.message} (${r.problems} problems)` }); await list.reload(true); }
    catch (err) { setMsg({ ok: false, text: err instanceof Error ? err.message : String(err) }); }
  };

  const total = data.sections.reduce((a, s) => a + s.total, 0);
  const solved = data.sections.reduce((a, s) => a + s.solved, 0);
  const query = q.trim().toLowerCase();

  return (
    <div>
      <PageHeader
        title="CSES tracker"
        subtitle={`All ${total} problems from the CSES Problem Set · list updated ${data.fetched_at ? new Date(data.fetched_at + "Z").toLocaleDateString() : "never"}`}
        actions={<Button onClick={refresh} title="Re-download the CSES list (at most once a week)"><RefreshCw className="h-4 w-4" /> Update list</Button>}
      />

      <div className="mb-6 grid gap-4 lg:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-surface p-5 shadow-sm">
          <div className="text-sm font-medium text-slate-500">Overall progress</div>
          <div className="mt-1 text-3xl font-extrabold text-slate-900">{solved}<span className="text-lg font-semibold text-slate-400"> / {total}</span></div>
          <ProgressBar value={solved} total={total} className="mt-3 h-2.5" color="bg-orange-500" />
        </div>
        <Card className="lg:col-span-2" title="Import from CSES">
          <form onSubmit={doImport} className="flex flex-col gap-2 sm:flex-row">
            <input value={csesId} onChange={(e) => setCsesId(e.target.value)} placeholder="Your CSES user ID (the number in cses.fi/user/…)" inputMode="numeric"
              className="min-w-0 flex-1 rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-indigo-400 focus:ring-2 focus:ring-indigo-100" />
            <Button type="submit" variant="primary" disabled={busy || !csesId.trim()}><Download className="h-4 w-4" /> {busy ? "Checking…" : "Import"}</Button>
          </form>
          {msg ? <p className={cx("mt-2 text-sm", msg.ok ? "text-emerald-700" : "text-amber-700")}>{msg.text}</p>
            : <p className="mt-2 text-xs text-slate-500">CSES currently hides user statistics from logged-out visitors, so ticking problems below is the reliable way.</p>}
        </Card>
      </div>

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <label className="flex flex-1 items-center gap-2 rounded-lg border border-slate-200 bg-surface px-3 py-2 shadow-sm sm:max-w-xs">
          <Search className="h-4 w-4 text-slate-400" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search problems" className="w-full bg-transparent text-sm outline-none" />
        </label>
        <Button onClick={() => setHideSolved((v) => !v)} className={hideSolved ? "!border-indigo-300 !bg-indigo-50 !text-indigo-700" : ""}>
          <EyeOff className="h-4 w-4" /> Hide solved
        </Button>
        <Button variant="ghost" onClick={() => setOpen(Object.fromEntries(data.sections.map((s) => [s.name, true])))}>Expand all</Button>
        <Button variant="ghost" onClick={() => setOpen({})}>Collapse all</Button>
      </div>

      <div className="space-y-3">
        {data.sections.map((s) => {
          const rows = s.problems.filter((p) => (!hideSolved || !p.solved_by_me) && (!query || p.title.toLowerCase().includes(query)));
          if (query && rows.length === 0) return null;
          const isOpen = open[s.name] || !!query;
          return (
            <section key={s.name} className="overflow-hidden rounded-2xl border border-slate-200 bg-surface shadow-sm">
              <button onClick={() => setOpen((o) => ({ ...o, [s.name]: !o[s.name] }))} className="flex w-full items-center gap-4 px-5 py-4 text-left hover:bg-slate-50">
                <ChevronDown className={cx("h-4 w-4 shrink-0 text-slate-400 transition", isOpen && "rotate-180")} />
                <span className="flex-1 font-semibold text-slate-900">{s.name}</span>
                <span className="hidden w-40 sm:block"><ProgressBar value={s.solved} total={s.total} className="h-1.5" color="bg-orange-500" /></span>
                <span className="w-14 text-right font-mono text-sm text-slate-500">{s.solved}/{s.total}</span>
              </button>
              {isOpen && (
                <ul className="divide-y divide-slate-100 border-t border-slate-100">
                  {rows.map((p) => (
                    <li key={p.id} className={cx("flex items-center gap-3 px-5 py-2.5 text-sm transition hover:bg-slate-50", p.solved_by_me && "bg-emerald-50/40")}>
                      <input type="checkbox" checked={p.solved_by_me} onChange={(e) => toggle(p.id, e.target.checked)}
                        className="h-4 w-4 shrink-0 cursor-pointer rounded accent-emerald-600" aria-label={`Mark ${p.title} solved`} />
                      <ExtLink href={p.url} className={cx("min-w-0 flex-1 truncate font-medium", p.solved_by_me ? "text-slate-400 line-through" : "text-slate-800")}>{p.title}</ExtLink>
                      {!hideTags && <span className="hidden max-w-[220px] truncate text-xs text-slate-400 md:block">{p.tags.join(", ")}</span>}
                      <span className="hidden w-20 text-right font-mono text-xs text-slate-400 sm:block" title="users who solved it">{p.solvers?.toLocaleString()}</span>
                      <span className="w-20 shrink-0 text-right"><Difficulty p={p} /></span>
                      <ToolsButton p={p} handle={handle} />
                    </li>
                  ))}
                  {rows.length === 0 && <li className="px-5 py-4 text-sm text-slate-500">All solved here. Nice!</li>}
                </ul>
              )}
            </section>
          );
        })}
      </div>
      <p className="mt-4 text-xs text-slate-500">Ratings marked est. are estimated from how many people solved each problem within its section, from 800 (most solved) to 2600 (fewest).</p>
    </div>
  );
}
