// Presentation slide theme — now sourced from the SHARED theme registry
// (shared/theme_engine) so dashboards, presentations and exports speak one visual
// language (Phase 18 unification). Slides still consume the flat `SlideTheme` shape;
// `appThemeToSlideTheme` adapts a registry AppTheme into it.

import {
  PRESENTATION_THEMES,
  PRESENTATION_THEME_LIST,
  DEFAULT_PRESENTATION_THEME_ID,
  type PresentationThemeId,
} from '@/shared/theme_engine/registry'
import type { AppTheme } from '@/shared/theme_engine/schema'
import { ensureReadable } from '@/presentation_engine_v2/design_system/consistency'

export type { PresentationThemeId }

export interface SlideTheme {
  id: PresentationThemeId | string
  label: string
  isDark: boolean
  // Colors
  background: string
  surface: string
  foreground: string
  muted: string
  accent: string
  accentSecondary: string
  border: string
  success: string
  warning: string
  danger: string
  // Gradients (CSS strings)
  heroGradient: string
  cardGradient: string
  accentGradient: string
  // Typography
  fontHeading: string
  fontBody: string
  // ECharts tokens
  chartPalette: string[]
  chartGrid: string
  chartAxis: string
}

/** Adapt a shared registry AppTheme into the flat SlideTheme the slides consume. */
export function appThemeToSlideTheme(a: AppTheme): SlideTheme {
  const bg = a.color.background
  return {
    id: a.meta.id,
    label: a.meta.label,
    isDark: a.meta.isDark,
    background: bg,
    surface: a.color.card,
    // Consistency guard: primary text must clear WCAG AA (4.5:1); secondary text the
    // large-text floor (3:1). Protects readability if a theme/override is low-contrast.
    foreground: ensureReadable(a.color.foreground, bg, 4.5),
    muted: ensureReadable(a.color.mutedForeground, bg, 3),
    accent: a.color.accent,
    accentSecondary: a.ppt.accentSecondary,
    border: a.color.border,
    success: a.color.success,
    warning: a.color.warning,
    danger: a.color.destructive,
    heroGradient: a.gradient.hero,
    cardGradient: a.gradient.card,
    accentGradient: a.gradient.primary,
    fontHeading: a.typography.fontHeading,
    fontBody: a.typography.fontBody,
    chartPalette: a.chart.palette,
    chartGrid: a.chart.grid,
    chartAxis: a.chart.axis,
  }
}

export const DEFAULT_SLIDE_THEME_ID: PresentationThemeId = DEFAULT_PRESENTATION_THEME_ID

// Adapted themes are pure functions of the registry — cache by id.
const _cache = new Map<string, SlideTheme>()

export function getSlideTheme(id?: string): SlideTheme {
  const key: PresentationThemeId =
    id && id in PRESENTATION_THEMES ? (id as PresentationThemeId) : DEFAULT_SLIDE_THEME_ID
  const hit = _cache.get(key)
  if (hit) return hit
  // JSON theme literals widen meta.category to `string`; structurally they are AppThemes.
  const st = appThemeToSlideTheme(PRESENTATION_THEMES[key] as unknown as AppTheme)
  _cache.set(key, st)
  return st
}

/** Theme metadata for presentation theme pickers. */
export const SLIDE_THEME_LIST = PRESENTATION_THEME_LIST
