// TypeScript types for the AI-generated dashboard JSON schema.
// Frontend renderers consume this — no business logic lives here.

import type { DecisionLayerSchema } from './decision'

// ── Filters ──────────────────────────────────────────────────────────────────

export type FilterType = 'dropdown' | 'multiselect' | 'date_range' | 'search' | 'slider'

export interface FilterSchema {
  id: string
  type: FilterType
  field: string
  label?: string
  value?: unknown
  options?: string[]
  min?: number
  max?: number
  // Executive filter curation (Phase 22.5 slice 3) — optional, render-only metadata.
  reasons?: string[]
  score?: number
  tier?: 'primary' | 'secondary'
}

// The curated executive filter bar: a focused primary set + an available secondary set.
export interface FilterSetSchema {
  primary: FilterSchema[]
  secondary: FilterSchema[]
}

// A semantic drill hierarchy (Phase 22 slice 8 / 22.5 slice 7).
export type DrillKind = 'entity' | 'geographic' | 'time'
export interface DrillPathSchema {
  name: string
  kind: DrillKind
  levels: string[]      // coarse → fine, e.g. ['Category Name', 'Product Name']
  confidence: number
}

// ── Sections ─────────────────────────────────────────────────────────────────

export interface SectionSchema {
  id: string
  title: string
  description?: string
}

// ── Layout ────────────────────────────────────────────────────────────────────

export interface LayoutSchema {
  widgetId: string
  x: number
  y: number
  w: number
  h: number
  minW?: number
  minH?: number
}

// ── Widget data shapes ────────────────────────────────────────────────────────
// Pre-computed by the backend/AI layer — renderers never aggregate raw data.

export interface KpiComputedData {
  value: number
  previousValue?: number
  change?: number
  changePercent?: number
  sparkline?: number[]
}

export interface ChartComputedData {
  categories?: string[]
  series?: { name: string; data: (number | null)[] }[]
  items?: { name: string; value: number }[]
  matrix?: { x: string; y: string; value: number }[]
  indicators?: { name: string; max?: number }[]
}

export interface TableComputedData {
  rows: Record<string, unknown>[]
  total?: number
}

export interface ForecastComputedData {
  historical: number[]
  forecast: number[]
  lower: number[]
  upper: number[]
  anomalies?: number[]
  labels?: string[]
}

// ── Widget schemas ────────────────────────────────────────────────────────────

interface BaseWidget {
  id: string
  section?: string
  title?: string
}

export type AggregationType = 'SUM' | 'AVG' | 'COUNT' | 'MAX' | 'MIN'
export type FormatType = 'currency' | 'number' | 'percent' | 'compact'

export interface KpiWidgetSchema extends BaseWidget {
  type: 'kpi'
  metric: string
  aggregation?: AggregationType
  format?: FormatType
  comparison?: {
    type: 'percentage_change' | 'absolute_change'
    previousPeriod?: boolean
    value?: number
    changePercent?: number
    label?: string                 // semantic period, e.g. "YoY" / "QoQ" (Phase 22 slice 6)
  }
  computedData?: KpiComputedData
  // Analytics Quality Sprint 1 — Semantic Metric Registry (additive; undefined for any KPI
  // widget not built through query_dashboard.builder._kpi_widget, e.g. narrative_graph's
  // separate "Signals" section cards).
  semanticType?: 'currency' | 'percentage' | 'ratio' | 'count' | 'index' | 'duration'
    | 'boolean' | 'score' | 'forecast_only' | 'unknown'
  unit?: string
  validationState?: 'validated' | 'warning' | 'unverifiable'
  semanticWarning?: string | null
}

export type ChartType =
  | 'line' | 'bar' | 'stacked_bar' | 'area'
  | 'pie' | 'donut' | 'scatter'
  | 'heatmap' | 'treemap' | 'radar' | 'funnel'

export interface ChartWidgetSchema extends BaseWidget {
  type: 'chart'
  chartType: ChartType
  xAxis?: string
  yAxis?: string
  groupBy?: string
  aggregation?: AggregationType
  filters?: string[]
  style?: {
    showLegend?: boolean
    smoothLines?: boolean
    stacked?: boolean
  }
  computedData?: ChartComputedData
}

export interface TableWidgetSchema extends BaseWidget {
  type: 'table'
  columns: string[]
  sortable?: boolean
  pagination?: boolean
  pageSize?: number
  computedData?: TableComputedData
}

// Phase 30 — standardized forecast metadata (one model label, one horizon expression).
export interface ForecastMetaSchema {
  model: string            // always "Mamba SSM"
  modelId?: string
  horizonSteps?: number
  grain?: string
  horizonDays: number
  horizonLabel: string     // "360 Days"
  confidence?: number
  confidencePct: number    // 95
  confidenceLabel?: string
  intervalPct?: number     // 95 (the CI band)
}

export interface ForecastWidgetSchema extends BaseWidget {
  type: 'forecast'
  model?: string
  metric: string
  forecastDays?: number
  confidenceInterval?: boolean
  anomalyDetection?: boolean
  computedData?: ForecastComputedData
  // Phase 30 — canonical metadata + the artifact this widget renders.
  forecastMeta?: ForecastMetaSchema
  artifactId?: string
}

export type InsightSeverity = 'positive' | 'negative' | 'neutral' | 'warning' | 'info'

export interface InsightWidgetSchema extends BaseWidget {
  type: 'insight'
  text: string
  severity?: InsightSeverity
  tags?: string[]
}

export type WidgetSchema =
  | KpiWidgetSchema
  | ChartWidgetSchema
  | TableWidgetSchema
  | ForecastWidgetSchema
  | InsightWidgetSchema

// ── Dashboard list card (returned by GET /api/dashboards) ────────────────────

export interface DashboardMeta {
  dashboardId: string
  title: string
  description?: string
  industry?: string
  widgetCount: number
  verbosity?: 'minimal' | 'medium' | 'detailed'
}

// ── Top-level dashboard ───────────────────────────────────────────────────────

export type DensityMode = 'spacious' | 'standard' | 'compact'

// Phase 22.5 S8 — quality score surfaced on the schema for the snapshot card.
export interface DashboardQualitySchema {
  overall: number              // 0–1
  renderable: boolean
  strengths?: string[]
  weaknesses?: string[]
}

// Phase 22.5 S5 — forecast entry surfaced on the schema.
export interface DashboardForecastSchema {
  measure: string
  quality: number
  confidence: 'high' | 'moderate' | 'low'
}

export interface DashboardSchema {
  dashboardId: string
  datasetId?: string          // present on Phase-12+ schemas; required for interactive filtering
  title: string
  description?: string
  industry?: string
  theme?: { themeId: string }
  verbosity?: 'minimal' | 'medium' | 'detailed'
  density?: DensityMode
  gridRowHeight?: number
  gridMargin?: number
  filters?: FilterSchema[]
  filterSet?: FilterSetSchema    // primary (default) + secondary (one click away)
  drillPaths?: DrillPathSchema[] // semantic hierarchies (Category ▸ Product, Country ▸ City)
  sections?: SectionSchema[]
  widgets: WidgetSchema[]
  layouts: LayoutSchema[]
  insights?: InsightWidgetSchema[]
  // Phase 22.5 optional enrichment (present on semantic dashboards)
  quality?: DashboardQualitySchema
  forecast?: DashboardForecastSchema[]
  // Phase 29B.4 — decision-first block rendered above the grid (KPIs demoted below).
  decisionLayer?: DecisionLayerSchema
  // Phase 30 — cross-surface forecast consistency report (present on packaged generations).
  analyticsConsistency?: AnalyticsConsistencySchema
}

// Phase 30 — the Analytics Consistency Report: proves one forecast/narrative per metric.
export interface AnalyticsConsistencySchema {
  metrics_analyzed: string[]
  forecast_source: string
  artifact_ids: Record<string, string>
  surfaces_checked: string[]
  checks: number
  mismatches: { metric: string; surface: string; field: string; expected: string; actual: string }[]
  passed: boolean
  consistency_score: number
}
