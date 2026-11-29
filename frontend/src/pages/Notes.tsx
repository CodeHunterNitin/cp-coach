import { useState } from "react";
import { useParams } from "react-router-dom";
import { NotebookPen, Search } from "lucide-react";
import { api, useApi, type Note } from "../api";
import { ProblemSheet } from "../components/ProblemTools";
import { Card, Empty, ErrorBox, ExtLink, Loading, PageHeader, SourceBadge } from "../components/ui";

const when = (iso: string) => new Date(iso.endsWith("Z") || iso.includes("+") ? iso : iso + "Z").toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });

export default function Notes() {
  const { handle = "" } = useParams();
  const notes = useApi(() => api.notes(handle), [handle]);
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<Note | null>(null);

  if (notes.error) return <ErrorBox error={notes.error} />;
  if (!notes.data) return <Loading what="Loading notes" rows={2} />;
  const list = notes.data.notes.filter((n) => (n.title + " " + n.text + " " + n.problem_id).toLowerCase().includes(q.toLowerCase()));

  return (
    <div>
      <PageHeader title="Problem notes" subtitle="Everything you wrote down while solving. Open a note to edit it, or add one from any problem's “Note” button."
        actions={
          <label className="flex items-center gap-2 rounded-lg border border-slate-200 bg-surface px-3 py-1.5 text-sm shadow-sm">
            <Search className="h-4 w-4 text-slate-400" />
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search notes" className="w-40 bg-transparent outline-none placeholder:text-slate-400" />
          </label>
        } />
      {notes.data.notes.length === 0 ? (
        <Card><Empty icon={<NotebookPen className="h-5 w-5" />} title="No notes yet">Press “Note” on any problem to save the key idea or the bug you hit.</Empty></Card>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {list.map((n) => (
            <article key={n.source + n.problem_id} className="flex flex-col rounded-2xl border border-slate-200/80 bg-surface p-4 shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
              <div className="flex items-center gap-2">
                <SourceBadge source={n.source} />
                <ExtLink href={n.url} className="min-w-0 flex-1 truncate font-semibold text-slate-900">{n.title || n.problem_id}</ExtLink>
                <span className="shrink-0 text-xs text-slate-400">{when(n.updated_at)}</span>
              </div>
              <p className="mt-2 line-clamp-5 flex-1 whitespace-pre-wrap text-sm leading-relaxed text-slate-700">{n.text}</p>
              <button type="button" onClick={() => setOpen(n)} className="mt-3 self-start text-xs font-medium text-indigo-700 hover:underline">Edit note</button>
            </article>
          ))}
          {list.length === 0 && <p className="text-sm text-slate-500">No notes match “{q}”.</p>}
        </div>
      )}
      {open && (
        <ProblemSheet handle={handle} initial="notes"
          p={{ source: open.source, id: open.problem_id, title: open.title || open.problem_id, url: open.url, rating: null, tags: [] }}
          onClose={() => { setOpen(null); void notes.reload(true); }} />
      )}
    </div>
  );
}
