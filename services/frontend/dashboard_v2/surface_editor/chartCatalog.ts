// Smart KPI & Chart Picker (UX Sprint) — the fixed, dataset-independent catalog of every
// visualization shape the studio can present as an option. Purely a discovery/UX list: picking
// an entry here biases the free-text query sent to the EXISTING /insert-chart endpoint (which
// still decides the final shape itself — see AddWidgetControl's `chartAddQuery`). No dashboard
// generation logic lives here.

import type { PickerKpi } from '@/shared/utilities/api'

export type CatalogChartType =
  | 'kpi_card' | 'line' | 'area' | 'bar' | 'stacked_bar' | 'pie' | 'donut'
  | 'scatter' | 'heatmap' | 'treemap' | 'radar' | 'funnel' | 'forecast' | 'table'

export interface ChartCatalogEntry {
  type: CatalogChartType
  label: string
  icon: string
  /** Free-text keyword appended to the measure name when building the insert-chart query. */
  queryHint: string
  /** True when this shape needs a time dimension in the dataset to make sense. */
  needsTime?: boolean
  /** True when this shape needs a categorical dimension to break down by. */
  needsCategory?: boolean
}

export const CHART_CATALOG: ChartCatalogEntry[] = [
  { type: 'kpi_card', label: 'KPI Card', icon: '▦', queryHint: '' },
  { type: 'line', label: 'Line Chart', icon: '📈', queryHint: 'trend', needsTime: true },
  { type: 'area', label: 'Area Chart', icon: '📉', queryHint: 'trend', needsTime: true },
  { type: 'bar', label: 'Bar Chart', icon: '📊', queryHint: 'by', needsCategory: true },
  { type: 'stacked_bar', label: 'Stacked Bar', icon: '📊', queryHint: 'breakdown by', needsCategory: true },
  { type: 'pie', label: 'Pie Chart', icon: '🥧', queryHint: 'share of', needsCategory: true },
  { type: 'donut', label: 'Donut Chart', icon: '🍩', queryHint: 'share of', needsCategory: true },
  { type: 'scatter', label: 'Scatter', icon: '⚬', queryHint: 'by', needsCategory: true },
  { type: 'heatmap', label: 'Heatmap', icon: '🔥', queryHint: 'by', needsCategory: true },
  { type: 'treemap', label: 'Treemap', icon: '🌳', queryHint: 'breakdown by', needsCategory: true },
  { type: 'radar', label: 'Radar', icon: '🕸️', queryHint: 'by', needsCategory: true },
  { type: 'funnel', label: 'Funnel', icon: '⏳', queryHint: 'breakdown by', needsCategory: true },
  { type: 'forecast', label: 'Forecast', icon: '📉', queryHint: 'forecast trend', needsTime: true },
  { type: 'table', label: 'Table', icon: '📋', queryHint: 'by' },
]

const SEMANTIC_BADGE: Record<PickerKpi['semanticType'], string> = {
  currency: '₹', percentage: '%', ratio: '÷', count: '#', index: '◉',
  duration: '⏱', boolean: '⚑', score: '★', forecast_only: '📉', unknown: '?',
}

export function badgeFor(semanticType: PickerKpi['semanticType']): string {
  return SEMANTIC_BADGE[semanticType] ?? '?'
}

/** Advisory-only chart suggestions for one selected KPI (mission Step 6). Never blocks any
 * other selection — every chart type remains pickable regardless of what's suggested. */
export function suggestedCharts(
  kpi: PickerKpi | undefined,
  hasTimeDimension: boolean,
  hasCategoricalDimension: boolean,
): CatalogChartType[] {
  if (!kpi) return []
  const out: CatalogChartType[] = []
  if (kpi.semanticType === 'forecast_only' || hasTimeDimension) {
    out.push('forecast', 'line', 'area')
  }
  out.push('kpi_card')
  if (hasCategoricalDimension) {
    out.push('bar', 'donut', 'treemap')
  }
  return Array.from(new Set(out))
}
