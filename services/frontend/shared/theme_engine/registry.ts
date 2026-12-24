// Static theme registry — all themes statically imported so Next.js bundles them.
// Adding a new theme: add JSON file + one entry here. No component changes needed.

import type { AppTheme } from './schema'

// ── Dashboard themes ──
import _bloomberg from '@/themes/dashboard/bloomberg_terminal.json'
import _nvidia from '@/themes/dashboard/nvidia_ai.json'
import _mckinsey from '@/themes/dashboard/mckinsey_consulting.json'
import _startup from '@/themes/dashboard/startup_modern.json'
import _light from '@/themes/dashboard/light.json'

// ── Presentation themes ──
import _boardroomLight from '@/themes/presentation/boardroom_light.json'
import _executiveDark from '@/themes/presentation/executive_dark.json'
import _investorPitch from '@/themes/presentation/investor_pitch.json'
import _canvaCreative from '@/themes/presentation/canva_creative.json'
import _luxuryCorporate from '@/themes/presentation/luxury_corporate.json'

// `satisfies AppTheme` gives compile-time type checking against the schema
// while preserving the exact inferred JSON literal type.
export const DASHBOARD_THEMES = {
  bloomberg_terminal: _bloomberg satisfies AppTheme,
  nvidia_ai: _nvidia satisfies AppTheme,
  mckinsey_consulting: _mckinsey satisfies AppTheme,
  startup_modern: _startup satisfies AppTheme,
  light: _light satisfies AppTheme,
} as const

export const PRESENTATION_THEMES = {
  boardroom_light: _boardroomLight satisfies AppTheme,
  executive_dark: _executiveDark satisfies AppTheme,
  investor_pitch: _investorPitch satisfies AppTheme,
  canva_creative: _canvaCreative satisfies AppTheme,
  luxury_corporate: _luxuryCorporate satisfies AppTheme,
} as const

export type ThemeId = keyof typeof DASHBOARD_THEMES
export type PresentationThemeId = keyof typeof PRESENTATION_THEMES

// DS v2: the default brand is the Stripe-restraint light system ('Clarity'). The dark
// 'bloomberg_terminal' and other themes remain selectable, but the product no longer
// boots into neon-cyber chrome.
export const DEFAULT_THEME_ID: ThemeId = 'light'
// DS V3: the default deck register is the light 'Boardroom' system (warm paper, ink serif
// headings, deep-teal accent) — McKinsey/board, not startup-pitch. 'executive_dark' and the
// other dramatic themes remain selectable as an opt-in register.
export const DEFAULT_PRESENTATION_THEME_ID: PresentationThemeId = 'boardroom_light'

export function getDashboardTheme(id: ThemeId): AppTheme {
  return DASHBOARD_THEMES[id]
}

export function getPresentationTheme(id: PresentationThemeId): AppTheme {
  return PRESENTATION_THEMES[id]
}

/** All dashboard theme metadata — used by theme pickers */
export const DASHBOARD_THEME_LIST = Object.values(DASHBOARD_THEMES).map((t) => ({
  id: t.meta.id as ThemeId,
  label: t.meta.label,
  description: t.meta.description,
  isDark: t.meta.isDark,
}))

/** All presentation theme metadata — used by presentation theme pickers */
export const PRESENTATION_THEME_LIST = Object.values(PRESENTATION_THEMES).map((t) => ({
  id: t.meta.id as PresentationThemeId,
  label: t.meta.label,
  description: t.meta.description,
  isDark: t.meta.isDark,
}))
