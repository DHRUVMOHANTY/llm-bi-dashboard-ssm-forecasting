// Backward-compatibility re-exports — existing imports from this file still work.
// New code should import directly from registry.ts or schema.ts.

export type { AppTheme } from './schema'
export {
  DASHBOARD_THEMES,
  PRESENTATION_THEMES,
  DASHBOARD_THEME_LIST,
  PRESENTATION_THEME_LIST,
  getDashboardTheme,
  getPresentationTheme,
  DEFAULT_THEME_ID as DEFAULT_THEME,
} from './registry'

export type { ThemeId, PresentationThemeId } from './registry'
