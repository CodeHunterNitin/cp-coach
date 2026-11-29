// Per-browser preferences (theme, hide tags, hide expected time). Stored in localStorage; works without it.
import { useSyncExternalStore } from "react";

export type ThemePref = "light" | "dark" | "system";
export interface Prefs {
  theme: ThemePref;
  hideTags: boolean;
  hideTime: boolean;
  hiddenTime: string[]; // problem keys ("cf:1520A") whose expected time is hidden
}

const KEY = "cpcoach.prefs.v1";
const DEFAULTS: Prefs = { theme: "system", hideTags: false, hideTime: false, hiddenTime: [] };

function load(): Prefs {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? { ...DEFAULTS, ...JSON.parse(raw) } : DEFAULTS;
  } catch {
    return DEFAULTS;
  }
}

let state: Prefs = load();
const listeners = new Set<() => void>();
const media = typeof window !== "undefined" && window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;

export function isDark(p: Prefs = state): boolean {
  return p.theme === "dark" || (p.theme === "system" && !!media?.matches);
}

function applyTheme() {
  document.documentElement.classList.toggle("dark", isDark());
}

export function setPrefs(patch: Partial<Prefs>) {
  state = { ...state, ...patch };
  try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private mode: keep in memory */ }
  applyTheme();
  listeners.forEach((l) => l());
}

media?.addEventListener?.("change", () => { applyTheme(); listeners.forEach((l) => l()); });
if (typeof document !== "undefined") applyTheme();

const subscribe = (l: () => void) => { listeners.add(l); return () => listeners.delete(l); };

export function usePrefs(): Prefs {
  return useSyncExternalStore(subscribe, () => state);
}

/** Resolved theme, re-rendering on change (system changes included). */
export function useDark(): boolean {
  return useSyncExternalStore(subscribe, () => isDark());
}

export const problemKey = (source: string, id: string) => `${source === "cses" ? "cses" : "cf"}:${id}`;

export function toggleHiddenTime(key: string) {
  const s = new Set(state.hiddenTime);
  if (s.has(key)) s.delete(key); else s.add(key);
  setPrefs({ hiddenTime: [...s] });
}

/** Same formula as the backend: ~20 min at your rating, doubling every +250. Rounded to 5, clipped to 5..150. */
export function expectedMinutes(problemRating: number | null, userRating: number | null | undefined): number | null {
  if (problemRating == null) return null;
  const u = userRating && userRating > 0 ? userRating : 800;
  const raw = 20 * 2 ** ((problemRating - u) / 250);
  return Math.max(5, Math.min(150, 5 * Math.round(raw / 5)));
}

export const fmtMinutes = (m: number) => (m >= 60 ? `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ""}` : `${m} min`);
