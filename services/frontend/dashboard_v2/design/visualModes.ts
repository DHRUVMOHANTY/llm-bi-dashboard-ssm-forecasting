// ── Dashboard visual modes ────────────────────────────────────────────────────────
//
// A visual mode is a user-chosen analytical register. Like the presentation style
// modes, it is a cognition-safe bundle of deterministic overrides composed into the
// existing renderer — it scales grid density and chart storytelling intensity, never
// restructures the layout or breaks hierarchy.

export type DashboardVisualMode = 'executive' | 'analytical' | 'cinematic' | 'operational'

export interface DashboardModeDef {
  id: DashboardVisualMode
  label: string
  description: string
  /** multiplies the grid margin (whitespace between widgets) */
  marginScale: number
  /** multiplies the grid row height */
  rowHeightScale: number
  /** chart storytelling intensity (fed to applyChartStory) */
  storyLevel: number
}

export const DASHBOARD_VISUAL_MODES: Record<DashboardVisualMode, DashboardModeDef> = {
  executive: {
    id: 'executive', label: 'Executive', description: 'Spacious, calm, headline-first',
    marginScale: 1.7, rowHeightScale: 1.18, storyLevel: 0.5,
  },
  analytical: {
    id: 'analytical', label: 'Analytical', description: 'Balanced working view',
    marginScale: 1.0, rowHeightScale: 1.0, storyLevel: 0.35,
  },
  cinematic: {
    id: 'cinematic', label: 'Cinematic', description: 'Big, editorial, rich annotation',
    marginScale: 2.0, rowHeightScale: 1.32, storyLevel: 0.72,
  },
  operational: {
    id: 'operational', label: 'Operational', description: 'Dense, compact, data-heavy',
    marginScale: 0.4, rowHeightScale: 0.78, storyLevel: 0.2,
  },
}

export const DASHBOARD_VISUAL_MODE_LIST: DashboardModeDef[] = Object.values(DASHBOARD_VISUAL_MODES)

// Neutral default when no mode is chosen — matches the prior baseline (margin/rowHeight
// from the schema, restrained chart storytelling).
const NEUTRAL: DashboardModeDef = {
  id: 'analytical', label: 'Analytical', description: '',
  marginScale: 1.0, rowHeightScale: 1.0, storyLevel: 0.35,
}

export function getDashboardVisualMode(mode: DashboardVisualMode | string | null | undefined): DashboardModeDef {
  if (!mode) return NEUTRAL
  return DASHBOARD_VISUAL_MODES[mode as DashboardVisualMode] ?? NEUTRAL
}
