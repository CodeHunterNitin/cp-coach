import { useParams } from "react-router-dom";
import { PartyPopper } from "lucide-react";
import { api, useApi } from "../api";
import { ToolsButton } from "../components/ProblemTools";
import { Card, Difficulty, Empty, ErrorBox, ExtLink, Loading, PageHeader, StaleBanner, Tags } from "../components/ui";

const ago = (t: number) => {
  const days = Math.floor((Date.now() / 1000 - t) / 86400);
  if (days < 1) return "today";
  if (days < 30) return `${days}d ago`;
  if (days < 365) return `${Math.floor(days / 30)}mo ago`;
  return `${Math.floor(days / 365)}y ago`;
};

export default function Upsolve() {
  const { handle = "" } = useParams();
  const recs = useApi(() => api.recommendations(handle), [handle]);
  if (recs.error) return <ErrorBox error={recs.error} />;
  if (!recs.data) return <Loading what="Loading your upsolve queue" />;
  const q = recs.data.upsolve;
  return (
    <div>
      <StaleBanner meta={recs.data.meta} />
      <PageHeader title="Upsolve queue" subtitle="Problems you tried during a contest but never got accepted, most recent first. These are the fastest rating wins." />
      <Card padded={false}>
        {q.length === 0 ? (
          <Empty icon={<PartyPopper className="h-5 w-5" />} title="Nothing to upsolve">Every problem you attempted in a contest has been accepted.</Empty>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[800px] text-sm">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/80 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <th className="px-5 py-3">Problem</th><th className="px-2 py-3">Contest</th><th className="px-2 py-3">Topics</th>
                  <th className="px-2 py-3 text-right">Difficulty</th><th className="px-2 py-3 text-right">Tries</th><th className="px-2 py-3 text-right">Last try</th><th className="px-5 py-3" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {q.map((u) => (
                  <tr key={u.problem.id} className="hover:bg-slate-50">
                    <td className="px-5 py-3">
                      <ExtLink href={u.problem.url} icon className="font-medium text-slate-800">{u.problem.title}</ExtLink>
                      <div className="font-mono text-[11px] text-slate-400">{u.problem.id}</div>
                    </td>
                    <td className="max-w-[220px] truncate px-2 py-3 text-slate-600" title={u.contest_name ?? ""}>{u.contest_name ?? u.problem.contest_id}</td>
                    <td className="px-2 py-3"><Tags tags={u.problem.tags} handle={handle} max={3} /></td>
                    <td className="px-2 py-3 text-right"><Difficulty p={u.problem} /></td>
                    <td className="px-2 py-3 text-right font-mono text-slate-600">{u.attempts}</td>
                    <td className="px-2 py-3 text-right text-slate-500">{ago(u.last_attempt)}</td>
                    <td className="px-5 py-3 text-right"><ToolsButton p={u.problem} handle={handle} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
