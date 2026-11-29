import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, BookOpen, Check, ExternalLink, Eye, SearchX, WifiOff } from "lucide-react";
import { usePrefs } from "../prefs";
import type { ApiError, Classification, Meta, Problem } from "../api";
import { rankFor } from "../rank";

export const pct = (x: number) => `${Math.round(x * 100)}%`;

export function cx(...c: (string | false | null | undefined)[]) {
  return c.filter(Boolean).join(" ");
}

export function PageHeader({ title, subtitle, actions }: { title: ReactNode; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-[28px]">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Card({ title, subtitle, children, className = "", right, padded = true }: {
  title?: ReactNode; subtitle?: ReactNode; children: ReactNode; className?: string; right?: ReactNode; padded?: boolean;
}) {
  return (
    <section className={cx("rounded-2xl border border-slate-200/80 bg-surface shadow-[0_1px_2px_rgba(15,23,42,0.04)]", className)}>
      {(title || right) && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-5 py-3.5">
          <div>
            {title && <h2 className="text-[15px] font-semibold text-slate-900">{title}</h2>}
            {subtitle && <p className="text-xs text-slate-500">{subtitle}</p>}
          </div>
          {right}
        </div>
      )}
      <div className={padded ? "p-5" : ""}>{children}</div>
    </section>
  );
}

export function Stat({ label, value, sub, icon, accent = "indigo" }: {
  label: string; value: ReactNode; sub?: ReactNode; icon?: ReactNode; accent?: "indigo" | "emerald" | "amber" | "sky" | "rose";
}) {
  const accents = {
    indigo: "bg-indigo-50 text-indigo-600", emerald: "bg-emerald-50 text-emerald-600", amber: "bg-amber-50 text-amber-600",
    sky: "bg-sky-50 text-sky-600", rose: "bg-rose-50 text-rose-600",
  };
  return (
    <div className="flex items-start gap-3 rounded-2xl border border-slate-200/80 bg-surface p-4 shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
      {icon && <div className={cx("grid h-10 w-10 shrink-0 place-items-center rounded-xl", accents[accent])}>{icon}</div>}
      <div className="min-w-0">
        <div className="text-xs font-medium text-slate-500">{label}</div>
        <div className="mt-0.5 text-2xl font-bold tracking-tight text-slate-900">{value}</div>
        {sub && <div className="truncate text-xs text-slate-500">{sub}</div>}
      </div>
    </div>
  );
}

export function SourceBadge({ source }: { source: Problem["source"] }) {
  return source === "cses" ? (
    <span className="inline-flex items-center rounded-md bg-orange-50 px-1.5 py-0.5 text-[11px] font-bold tracking-wide text-orange-700 ring-1 ring-orange-200">CSES</span>
  ) : (
    <span className="inline-flex items-center rounded-md bg-blue-50 px-1.5 py-0.5 text-[11px] font-bold tracking-wide text-blue-700 ring-1 ring-blue-200">CF</span>
  );
}

/** Difficulty pill coloured like Codeforces ranks. */
export function Difficulty({ p, rating }: { p?: Problem; rating?: number | null }) {
  const r = p ? p.rating : rating;
  if (r == null) return <span className="text-xs text-slate-400">unrated</span>;
  const k = rankFor(r);
  return (
    <span
      className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-mono text-xs font-medium"
      style={{ color: k.color, background: k.tint }}
      title={p?.rating_is_estimate ? "Estimated from how many people solved it on CSES" : `Codeforces rating (${k.name})`}
    >
      {r}
      {p?.rating_is_estimate && <span className="font-sans text-[10px] opacity-70">est.</span>}
    </span>
  );
}

export function RatingText({ rating, className = "" }: { rating: number | null | undefined; className?: string }) {
  if (rating == null) return <span className={cx("text-slate-400", className)}>Unrated</span>;
  return <span className={className} style={{ color: rankFor(rating).color }}>{rating}</span>;
}

export function Tags({ tags, handle, max = 4 }: { tags: string[]; handle?: string; max?: number }) {
  const { hideTags } = usePrefs();
  const [reveal, setReveal] = useState(false);
  if (hideTags && !reveal && tags.some((t) => !t.startsWith("*"))) {
    return (
      <button type="button" onClick={(e) => { e.preventDefault(); e.stopPropagation(); setReveal(true); }}
        title="Tags are hidden in Settings. Click to show them for this problem."
        className="inline-flex items-center gap-1 rounded-md border border-dashed border-slate-300 px-1.5 py-0.5 text-[11px] font-medium text-slate-500 transition hover:border-indigo-300 hover:text-indigo-700">
        <Eye className="h-3 w-3" /> Show tags
      </button>
    );
  }
  const shown = tags.filter((t) => !t.startsWith("*")).slice(0, max);
  const extra = tags.length - shown.length;
  return (
    <div className="flex flex-wrap gap-1">
      {shown.map((t) =>
        handle ? (
          <Link key={t} to={`/u/${handle}/topics?tag=${encodeURIComponent(t)}`}
            className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-600 transition hover:bg-indigo-50 hover:text-indigo-700">
            {t}
          </Link>
        ) : (
          <span key={t} className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-600">{t}</span>
        ),
      )}
      {extra > 0 && <span className="px-1 text-[11px] text-slate-400">+{extra}</span>}
    </div>
  );
}

const chipColors: Record<Classification, string> = {
  weak: "bg-rose-50 text-rose-700 ring-rose-200 hover:bg-rose-100",
  developing: "bg-amber-50 text-amber-700 ring-amber-200 hover:bg-amber-100",
  strong: "bg-emerald-50 text-emerald-700 ring-emerald-200 hover:bg-emerald-100",
};
const dotColors: Record<Classification, string> = { weak: "bg-rose-500", developing: "bg-amber-500", strong: "bg-emerald-500" };

export function Chip({ tag, cls, handle }: { tag: string; cls: Classification; handle?: string }) {
  const body = (
    <>
      <span className={cx("h-1.5 w-1.5 rounded-full", dotColors[cls])} />
      {tag}
    </>
  );
  const c = cx("inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ring-1 ring-inset transition", chipColors[cls]);
  return handle ? <Link to={`/u/${handle}/topics?tag=${encodeURIComponent(tag)}`} className={c}>{body}</Link> : <span className={c}>{body}</span>;
}

export function ClassBadge({ cls }: { cls: Classification }) {
  return <Chip tag={cls[0].toUpperCase() + cls.slice(1)} cls={cls} />;
}

export function ProgressBar({ value, total, color = "bg-indigo-600", className = "h-2" }: { value: number; total: number; color?: string; className?: string }) {
  const w = total > 0 ? Math.min(100, (100 * value) / total) : 0;
  return (
    <div className={cx("w-full overflow-hidden rounded-full bg-slate-100", className)}>
      <div className={cx("h-full rounded-full transition-all duration-500", color)} style={{ width: `${w}%` }} />
    </div>
  );
}

export function StaleBanner({ meta }: { meta?: Meta | null }) {
  if (!meta?.stale) return null;
  return (
    <div className="mb-5 flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-sm text-amber-900">
      <AlertTriangle className="h-4 w-4 shrink-0" /> {meta.stale_message ?? "Showing cached data."}
    </div>
  );
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={cx("animate-pulse rounded-xl bg-slate-200/70", className)} />;
}

export function Loading({ what = "Loading", rows = 3 }: { what?: string; rows?: number }) {
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3 text-sm text-slate-500">
        <span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-300 border-t-indigo-600" />
        {what}…
        <span className="hidden text-xs text-slate-400 sm:inline">The first visit for a handle takes ~10 s (Codeforces allows 1 request every 2 s).</span>
      </div>
      <div className="grid grid-cols-2 gap-4" style={{ gridTemplateColumns: `repeat(auto-fit, minmax(160px, 1fr))` }}>
        {Array.from({ length: rows }).map((_, i) => <Skeleton key={i} className="h-28" />)}
      </div>
      <Skeleton className="h-64" />
    </div>
  );
}

export function ErrorBox({ error }: { error: ApiError }) {
  const notFound = error.status === 404;
  const down = error.status === 503 || error.status === 0;
  const Icon = notFound ? SearchX : down ? WifiOff : AlertTriangle;
  return (
    <div className="mx-auto mt-10 max-w-md rounded-2xl border border-slate-200 bg-surface p-8 text-center shadow-sm">
      <div className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-rose-50 text-rose-600"><Icon className="h-6 w-6" /></div>
      <h2 className="mt-4 text-lg font-semibold text-slate-900">
        {notFound ? "Handle not found" : down ? "Can't reach Codeforces right now" : "Something went wrong"}
      </h2>
      <p className="mt-1 text-sm text-slate-500">{error.message}</p>
      <Link to="/" className="mt-5 inline-flex rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500">
        {notFound ? "Try another handle" : "Back to start"}
      </Link>
    </div>
  );
}

export function Empty({ icon, title, children }: { icon?: ReactNode; title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-12 text-center">
      {icon && <div className="mb-3 grid h-11 w-11 place-items-center rounded-full bg-slate-100 text-slate-500">{icon}</div>}
      <div className="font-medium text-slate-800">{title}</div>
      {children && <div className="mt-1 max-w-sm text-sm text-slate-500">{children}</div>}
    </div>
  );
}

export function ExtLink({ href, children, className = "", icon = false }: { href: string; children: ReactNode; className?: string; icon?: boolean }) {
  return (
    <a href={href} target="_blank" rel="noreferrer" className={cx("inline-flex items-center gap-1 hover:text-indigo-700 hover:underline", className)}>
      {children}
      {icon && <ExternalLink className="h-3.5 w-3.5 opacity-60" />}
    </a>
  );
}

export function ResourceLink({ name, url }: { name: string | null; url: string | null }) {
  if (!url) return null;
  return (
    <a href={url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 text-xs font-medium text-indigo-700 hover:underline">
      <BookOpen className="h-3.5 w-3.5" /> {name}
    </a>
  );
}

export function SolvedMark({ solved }: { solved: boolean }) {
  return solved ? (
    <span className="grid h-6 w-6 place-items-center rounded-full bg-emerald-500 text-white"><Check className="h-3.5 w-3.5" strokeWidth={3} /></span>
  ) : (
    <span className="block h-6 w-6 rounded-full border-2 border-slate-200" />
  );
}

export function Button({ children, onClick, disabled, variant = "secondary", className = "", type = "button", title }: {
  children: ReactNode; onClick?: () => void; disabled?: boolean; variant?: "primary" | "secondary" | "ghost"; className?: string;
  type?: "button" | "submit"; title?: string;
}) {
  const v = {
    primary: "bg-indigo-600 text-white hover:bg-indigo-500 shadow-sm",
    secondary: "border border-slate-200 bg-surface text-slate-700 hover:bg-slate-50 shadow-sm",
    ghost: "text-slate-600 hover:bg-slate-100",
  }[variant];
  return (
    <button type={type} title={title} onClick={onClick} disabled={disabled}
      className={cx("inline-flex items-center justify-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-50", v, className)}>
      {children}
    </button>
  );
}
