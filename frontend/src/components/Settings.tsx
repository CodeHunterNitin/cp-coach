import { useEffect, useRef, useState } from "react";
import { Monitor, Moon, Settings2, Sun } from "lucide-react";
import { api } from "../api";
import { setPrefs, useDark, usePrefs, type ThemePref } from "../prefs";
import { cx } from "./ui";

function Toggle({ checked, onChange, label, hint }: { checked: boolean; onChange: (v: boolean) => void; label: string; hint: string }) {
  return (
    <label className="flex cursor-pointer items-start justify-between gap-3 py-2">
      <span>
        <span className="block text-sm font-medium text-slate-800">{label}</span>
        <span className="block text-xs text-slate-500">{hint}</span>
      </span>
      <button type="button" role="switch" aria-checked={checked} onClick={() => onChange(!checked)}
        className={cx("relative mt-0.5 h-5 w-9 shrink-0 rounded-full transition", checked ? "bg-indigo-600" : "bg-slate-300")}>
        <span className={cx("absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-all", checked ? "left-[18px]" : "left-0.5")} />
      </button>
    </label>
  );
}

export function SettingsPanel() {
  const prefs = usePrefs();
  const themes: { v: ThemePref; label: string; icon: typeof Sun }[] = [
    { v: "light", label: "Light", icon: Sun }, { v: "dark", label: "Dark", icon: Moon }, { v: "system", label: "System", icon: Monitor },
  ];
  return (
    <div>
      <div className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">Theme</div>
      <div className="grid grid-cols-3 gap-1 rounded-lg bg-slate-100 p-1">
        {themes.map(({ v, label, icon: Icon }) => (
          <button key={v} type="button" onClick={() => setPrefs({ theme: v })}
            className={cx("inline-flex items-center justify-center gap-1 rounded-md px-2 py-1 text-xs font-medium transition",
              prefs.theme === v ? "bg-surface text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-800")}>
            <Icon className="h-3.5 w-3.5" /> {label}
          </button>
        ))}
      </div>
      <div className="mt-3 divide-y divide-slate-100">
        <Toggle checked={prefs.hideTags} onChange={(v) => setPrefs({ hideTags: v })} label="Hide tags" hint="Don't spoil the technique. Reveal per problem." />
        <Toggle checked={prefs.hideTime} onChange={(v) => setPrefs({ hideTime: v })} label="Hide expected time" hint="Hide time estimates everywhere. You can also hide them per problem." />
      </div>
    </div>
  );
}

/** Gear button that opens the settings popover. `up` opens above (sidebar), otherwise below (top bar). */
export function SettingsButton({ up = false, className = "" }: { up?: boolean; className?: string }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", esc); };
  }, [open]);
  return (
    <div ref={ref} className={cx("relative", className)}>
      <button type="button" onClick={() => setOpen((v) => !v)} aria-label="Settings" aria-expanded={open} title="Settings"
        className={cx("grid h-8 w-8 place-items-center rounded-lg border border-slate-200 bg-surface text-slate-500 hover:bg-slate-50", open && "text-indigo-600")}>
        <Settings2 className="h-4 w-4" />
      </button>
      {open && (
        <div className={cx("fade-in absolute z-40 w-72 rounded-xl border border-slate-200 bg-surface p-4 shadow-xl",
          up ? "bottom-10 left-0" : "right-0 top-10")}>
          <SettingsPanel />
        </div>
      )}
    </div>
  );
}

export function ThemeButton() {
  const dark = useDark();
  return (
    <button type="button" onClick={() => setPrefs({ theme: dark ? "light" : "dark" })} aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}
      className="grid h-9 w-9 place-items-center rounded-lg border border-slate-200 bg-surface text-slate-600 hover:bg-slate-50">
      {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
    </button>
  );
}

/** Fires browser notifications for saved contest reminders while the app is open. */
export function useContestReminders(handle: string) {
  useEffect(() => {
    if (!handle || !("Notification" in window)) return;
    let timers: number[] = [];
    let cancelled = false;
    const schedule = async () => {
      timers.forEach(clearTimeout);
      timers = [];
      if (Notification.permission !== "granted") return;
      try {
        const d = await api.contests(handle);
        if (cancelled) return;
        const now = Date.now();
        for (const c of d.upcoming) {
          if (c.reminder_minutes == null) continue;
          const at = c.start * 1000 - c.reminder_minutes * 60_000;
          const key = `cpcoach.notified.${c.id}.${c.reminder_minutes}`;
          let done = false;
          try { done = localStorage.getItem(key) === "1"; } catch { /* ignore */ }
          if (done || c.start * 1000 < now || at - now > 2 ** 31 - 1) continue;
          timers.push(window.setTimeout(() => {
            try { localStorage.setItem(key, "1"); } catch { /* ignore */ }
            new Notification(c.name, { body: `Starts ${new Date(c.start * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}. Good luck!`, tag: key });
          }, Math.max(0, at - now)));
        }
      } catch { /* backend unreachable: skip */ }
    };
    void schedule();
    const t = window.setInterval(schedule, 10 * 60_000); // pick up reminder changes
    return () => { cancelled = true; clearInterval(t); timers.forEach(clearTimeout); };
  }, [handle]);
}
