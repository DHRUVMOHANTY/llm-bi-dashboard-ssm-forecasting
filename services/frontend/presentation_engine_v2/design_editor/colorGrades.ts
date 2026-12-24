// ── Design Editor · Accent / color grading ────────────────────────────────────────
//
// A curated accent palette re-grades the whole deck's accent identity — bars, gradients,
// glows, chart lead color, markers. Curated (not freeform hex) so the result stays
// cognition-safe and on-brand. Applied by overriding the resolved SlideTheme's accent
// tokens before ds + slides consume them; everything re-derives.

import type { SlideTheme } from '@/presentation_engine_v2/themes'

export interface ColorGrade {
  id: string
  label: string
  accent: string
  secondary: string
}

export const COLOR_GRADES: ColorGrade[] = [
  { id: 'aurora',  label: 'Aurora',  accent: '#22d3ee', secondary: '#0891b2' },
  { id: 'emerald', label: 'Emerald', accent: '#34d399', secondary: '#059669' },
  { id: 'violet',  label: 'Violet',  accent: '#a78bfa', secondary: '#7c3aed' },
  { id: 'azure',   label: 'Azure',   accent: '#60a5fa', secondary: '#2563eb' },
  { id: 'amber',   label: 'Amber',   accent: '#fbbf24', secondary: '#d97706' },
  { id: 'rose',    label: 'Rose',    accent: '#fb7185', secondary: '#e11d48' },
  { id: 'gold',    label: 'Gold',    accent: '#e8c86d', secondary: '#c9a84c' },
]

const _byId = new Map(COLOR_GRADES.map((g) => [g.id, g]))

export function getColorGrade(id: string | null | undefined): ColorGrade | null {
  if (!id) return null
  return _byId.get(id) ?? null
}

/** Override a theme's accent identity with a chosen grade. Returns the theme unchanged
 *  when no grade is selected (stable reference for memoization). */
export function applyAccentGrade(theme: SlideTheme, gradeId: string | null | undefined): SlideTheme {
  const g = getColorGrade(gradeId)
  if (!g) return theme
  return {
    ...theme,
    accent: g.accent,
    accentSecondary: g.secondary,
    accentGradient: `linear-gradient(135deg, ${g.accent} 0%, ${g.secondary} 100%)`,
    // Lead the chart palette with the new accent so charts feel part of the grade.
    chartPalette: [g.accent, ...theme.chartPalette.filter((c) => c.toLowerCase() !== g.accent.toLowerCase())],
  }
}
