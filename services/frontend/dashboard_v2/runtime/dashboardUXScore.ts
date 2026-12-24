// Dashboard UX Score (Phase 23 Slice 7).
// Measures how well the dashboard follows good layout/UX patterns — distinct from
// DashboardQualityScore (Phase 22.5 S8) which measures data/content quality.
// Pure client-side computation from the schema; no API call needed.

import type { DashboardSchema } from '@/shared/schema_types/dashboard'

export type UXGrade = 'excellent' | 'good' | 'fair' | 'needs work'

export interface DashboardUXComponents {
  layout: number      // exec_summary + kpi_overview hierarchy
  balance: number     // widget count in sweet spot, insight ratio
  filters: number     // filter curation (primary/secondary split)
  depth: number       // forecast + theme section diversity
  navigation: number  // drill paths + section count
}

export interface DashboardUXScore {
  overall: number             // 0–1
  grade: UXGrade
  components: DashboardUXComponents
  tooltip: string             // human-readable breakdown for title attribute
}

const WEIGHTS: DashboardUXComponents = {
  layout: 0.30,
  balance: 0.25,
  filters: 0.20,
  depth: 0.15,
  navigation: 0.10,
}

function pct(v: number) { return `${Math.round(v * 100)}%` }

export function scoreDashboardUX(schema: DashboardSchema): DashboardUXScore {
  const sections = schema.sections ?? []
  const sectionIds = new Set(sections.map((s) => s.id))
  const widgets = schema.widgets

  const kpiWidgets    = widgets.filter((w) => w.type === 'kpi')
  const forecastWidgets = widgets.filter((w) => w.type === 'forecast')
  const insightWidgets  = widgets.filter((w) => w.type === 'insight')
  const filterCount   = schema.filters?.length ?? 0
  const hasFilterSet  = Boolean(schema.filterSet)
  const hasDrillPaths = Boolean(schema.drillPaths?.length)
  const hasForecast   = forecastWidgets.length > 0 || (schema.forecast?.length ?? 0) > 0

  // ── 1. Layout hierarchy (0.30) ─────────────────────────────────────────────
  // Best: exec_summary + kpi_overview both present → clean above-the-fold story.
  const hasExecSummary = sectionIds.has('executive_summary')
  const hasKpiOverview = sectionIds.has('kpi_overview')
  let layout = 0
  if (hasExecSummary && hasKpiOverview) layout = 1.0
  else if (hasKpiOverview)              layout = 0.70
  else if (kpiWidgets.length > 0)       layout = 0.40
  else                                  layout = 0.10

  // ── 2. Content balance (0.25) ──────────────────────────────────────────────
  // Sweet spot: 6–20 widgets. Too few = sparse; too many = cluttered.
  // Also penalise decks that are > 50% insight widgets (wall-of-text).
  const total = widgets.length
  const insightRatio = total > 0 ? insightWidgets.length / total : 0
  let balance = 1.0
  if      (total < 4)  balance = 0.30
  else if (total < 6)  balance = 0.65
  else if (total > 30) balance = 0.40
  else if (total > 20) balance = 0.70
  if (insightRatio > 0.5) balance *= 0.70

  // ── 3. Filter curation (0.20) ──────────────────────────────────────────────
  // Curated primary/secondary split = best. No filters = neutral-good (optional).
  let filters = 0.80    // no filters — neutral
  if (filterCount > 0) {
    if (hasFilterSet)           filters = 1.00
    else if (filterCount <= 5)  filters = 0.70
    else                        filters = 0.40  // too many uncurated primary filters
  }

  // ── 4. Analytical depth (0.15) ─────────────────────────────────────────────
  // Beyond KPIs: at least two theme sections + forecast = full analytical story.
  const themeSecCount = sections.filter(
    (s) => !['executive_summary', 'kpi_overview'].includes(s.id),
  ).length
  let depth = 0
  if (hasForecast && themeSecCount >= 2)    depth = 1.00
  else if (hasForecast || themeSecCount >= 2) depth = 0.70
  else if (themeSecCount >= 1)              depth = 0.45
  else                                      depth = 0.20

  // ── 5. Navigation structure (0.10) ─────────────────────────────────────────
  // Drill paths provide navigation depth; ≥ 3 sections gives clear skeleton.
  let navigation = 0.40
  if (hasDrillPaths)      navigation += 0.35
  if (sections.length >= 3) navigation += 0.25
  navigation = Math.min(1.0, navigation)

  const overall =
    layout     * WEIGHTS.layout     +
    balance    * WEIGHTS.balance    +
    filters    * WEIGHTS.filters    +
    depth      * WEIGHTS.depth      +
    navigation * WEIGHTS.navigation

  const grade: UXGrade =
    overall >= 0.85 ? 'excellent' :
    overall >= 0.70 ? 'good'      :
    overall >= 0.55 ? 'fair'      : 'needs work'

  const tooltip = [
    `UX Score: ${pct(overall)} (${grade})`,
    `Layout hierarchy ${pct(layout)}`,
    `Content balance ${pct(balance)}`,
    `Filter curation ${pct(filters)}`,
    `Analytical depth ${pct(depth)}`,
    `Navigation ${pct(navigation)}`,
  ].join('\n')

  return {
    overall: Math.round(overall * 1000) / 1000,
    grade,
    components: { layout, balance, filters, depth, navigation },
    tooltip,
  }
}
