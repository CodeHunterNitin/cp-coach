import type { ReactNode } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { AlertTriangle, BookOpen, Lightbulb, ScanSearch } from "lucide-react";
import { api, useApi, type Guide } from "../api";
import { Card, ErrorBox, Loading, PageHeader, cx } from "../components/ui";

function Section({ icon, title, items, tone }: { icon: ReactNode; title: string; items: string[]; tone: string }) {
  return (
    <div>
      <div className={cx("mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide", tone)}>{icon}{title}</div>
      <ul className="space-y-1.5">
        {items.map((x) => <li key={x} className="flex gap-2 text-sm leading-relaxed text-slate-700"><span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-slate-400" />{x}</li>)}
      </ul>
    </div>
  );
}

export function GuideBody({ g, handle }: { g: Guide; handle?: string }) {
  return (
    <div className="space-y-5">
      <p className="text-[15px] leading-relaxed text-slate-700">{g.summary}</p>
      <div className="grid gap-5 md:grid-cols-2">
        <Section icon={<ScanSearch className="h-3.5 w-3.5" />} title="When to reach for it" items={g.recognise} tone="text-sky-700" />
        <Section icon={<Lightbulb className="h-3.5 w-3.5" />} title="Key ideas" items={g.key_ideas} tone="text-emerald-700" />
        <Section icon={<AlertTriangle className="h-3.5 w-3.5" />} title="Common pitfalls" items={g.pitfalls} tone="text-rose-700" />
        <div>
          <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-indigo-700"><BookOpen className="h-3.5 w-3.5" />Read more</div>
          <ul className="space-y-1.5">
            {g.resources.map(([name, url]) => (
              <li key={url}><a href={url} target="_blank" rel="noreferrer" className="text-sm font-medium text-indigo-700 hover:underline">{name}</a></li>
            ))}
          </ul>
          {handle && (
            <Link to={`/u/${encodeURIComponent(handle)}/topics?tag=${encodeURIComponent(g.tag)}`}
              className="mt-4 inline-flex rounded-lg bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-indigo-500">
              Practise {g.tag}
            </Link>
          )}
        </div>
      </div>
    </div>
  );
}

export default function Guides() {
  const { handle = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const guides = useApi(() => api.guides(), []);
  if (guides.error) return <ErrorBox error={guides.error} />;
  if (!guides.data) return <Loading what="Loading guides" rows={2} />;
  const list = guides.data.guides;
  const sel = list.find((g) => g.tag === params.get("tag")) ?? list[0];

  return (
    <div>
      <PageHeader title="Topic guides" subtitle="A one-page primer for each technique: how to spot it, the core ideas, the usual traps, and where to read more." />
      <div className="grid gap-6 lg:grid-cols-[240px_1fr]">
        <aside className="lg:sticky lg:top-8 lg:self-start">
          <div className="scroll-thin flex gap-1.5 overflow-x-auto rounded-2xl border border-slate-200 bg-surface p-2 shadow-sm lg:max-h-[calc(100vh-140px)] lg:flex-col lg:overflow-y-auto">
            {list.map((g) => (
              <button key={g.tag} type="button" onClick={() => setParams({ tag: g.tag }, { replace: true })}
                className={cx("shrink-0 rounded-lg px-3 py-2 text-left text-sm capitalize transition",
                  g.tag === sel?.tag ? "bg-indigo-50 font-semibold text-indigo-700" : "text-slate-700 hover:bg-slate-50")}>
                {g.tag}
              </button>
            ))}
          </div>
        </aside>
        {sel && <Card title={<span className="text-lg">{sel.title}</span>}><GuideBody g={sel} handle={handle} /></Card>}
      </div>
    </div>
  );
}
