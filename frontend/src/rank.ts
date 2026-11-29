// Codeforces rank names, thresholds and their conventional colours (lighter variants for the dark theme).
import { isDark } from "./prefs";

export interface Rank { name: string; min: number; color: string; tint: string }
type RankDef = { name: string; min: number; light: string; dark: string };

const DEFS: RankDef[] = [
  { name: "Newbie", min: 0, light: "#6b7280", dark: "#a3abb8" },
  { name: "Pupil", min: 1200, light: "#15803d", dark: "#4ade80" },
  { name: "Specialist", min: 1400, light: "#0e9384", dark: "#2dd4bf" },
  { name: "Expert", min: 1600, light: "#2563eb", dark: "#60a5fa" },
  { name: "Candidate Master", min: 1900, light: "#a21caf", dark: "#e879f9" },
  { name: "Master", min: 2100, light: "#ea580c", dark: "#fb923c" },
  { name: "International Master", min: 2300, light: "#ea580c", dark: "#fb923c" },
  { name: "Grandmaster", min: 2400, light: "#dc2626", dark: "#f87171" },
  { name: "International Grandmaster", min: 2600, light: "#dc2626", dark: "#f87171" },
  { name: "Legendary Grandmaster", min: 3000, light: "#b91c1c", dark: "#ef4444" },
];

function toRank(d: RankDef): Rank {
  const color = isDark() ? d.dark : d.light;
  return { name: d.name, min: d.min, color, tint: `color-mix(in srgb, ${color} ${isDark() ? 18 : 12}%, transparent)` };
}

export const RANKS = DEFS; // thresholds only; use rankFor() for colours

export function rankFor(rating: number | null | undefined): Rank {
  const r = rating ?? 0;
  let out = DEFS[0];
  for (const k of DEFS) if (r >= k.min) out = k;
  return toRank(out);
}

export function nextRank(rating: number | null | undefined): Rank | null {
  const r = rating ?? 0;
  const d = DEFS.find((k) => k.min > r);
  return d ? toRank(d) : null;
}
