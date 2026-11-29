// Chart palette: validated reference categorical order. Fixed order, never cycled.
// Codeforces is always series 1 (blue), CSES always series 2 (orange) — color follows the entity.
import { useDark } from "../prefs";

export const SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"];
export const CF_COLOR = SERIES[0];
export const CSES_COLOR = SERIES[1];

/** Theme-dependent chart chrome (grid, axis text, tooltip, cursor, bar separators). */
export function useChart() {
  const dark = useDark();
  return dark
    ? {
        dark, grid: "#2a3549", axis: { fontSize: 12, fill: "#94a3b8" }, cursor: "#1c2638", sep: "#121a2b", muted: "#6b7a92", label: "#b4c0d0",
        tooltip: { borderRadius: 8, border: "1px solid #2a3549", fontSize: 12, background: "#121a2b", color: "#e5eaf1" },
      }
    : {
        dark, grid: "#e2e8f0", axis: { fontSize: 12, fill: "#64748b" }, cursor: "#f1f5f9", sep: "#ffffff", muted: "#94a3b8", label: "#475569",
        tooltip: { borderRadius: 8, border: "1px solid #e2e8f0", fontSize: 12, background: "#ffffff", color: "#1e293b" },
      };
}
