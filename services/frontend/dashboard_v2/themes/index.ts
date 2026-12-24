// Re-exports from the shared theme engine — use these inside dashboard_v2.
export {
  DASHBOARD_THEMES as THEMES,
  DASHBOARD_THEME_LIST,
  getDashboardTheme,
  DEFAULT_THEME_ID as DEFAULT_THEME,
} from '@/shared/theme_engine/registry'

export type { ThemeId } from '@/shared/theme_engine/registry'
export type { AppTheme } from '@/shared/theme_engine/schema'
