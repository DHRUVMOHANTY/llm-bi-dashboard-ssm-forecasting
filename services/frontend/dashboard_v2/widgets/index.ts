// Widget component registry — adding a new widget: create component + add one entry here.
// The renderer never needs to change.

import type React from 'react'
import type { WidgetSchema } from '@/shared/schema_types/dashboard'

export { WidgetWrapper } from './WidgetWrapper'
export { KPIWidget } from './KPIWidget'
export { ChartWidget } from './ChartWidget'
export { TableWidget } from './TableWidget'
export { InsightWidget } from './InsightWidget'
export { ForecastWidget } from './ForecastWidget'

// ── Type definitions ──────────────────────────────────────────────────────────

export type WidgetType =
  | 'kpi' | 'chart' | 'table' | 'forecast' | 'insight'

export interface WidgetDefinition {
  type: WidgetType
  label: string
  defaultW: number
  defaultH: number
  minW: number
  minH: number
}

export const WIDGET_REGISTRY: Record<WidgetType, WidgetDefinition> = {
  kpi:      { type: 'kpi',      label: 'KPI Card',       defaultW: 3,  defaultH: 2, minW: 2, minH: 2 },
  chart:    { type: 'chart',    label: 'Chart',           defaultW: 6,  defaultH: 4, minW: 4, minH: 3 },
  table:    { type: 'table',    label: 'Data Table',      defaultW: 12, defaultH: 5, minW: 6, minH: 4 },
  forecast: { type: 'forecast', label: 'Forecast Chart',  defaultW: 8,  defaultH: 5, minW: 6, minH: 4 },
  insight:  { type: 'insight',  label: 'AI Insight',      defaultW: 4,  defaultH: 3, minW: 3, minH: 2 },
}

/** Props every widget renderer component receives */
export interface WidgetRendererProps {
  schema: WidgetSchema
  animationIndex?: number
}

// ── Runtime dispatcher ────────────────────────────────────────────────────────
// Used by DashboardRenderer — TypeScript narrows the widget type inside each case.
// Lazy imports prevent loading all widget code before it's needed.

export async function importWidget(type: WidgetType): Promise<React.ComponentType<WidgetRendererProps>> {
  switch (type) {
    case 'kpi':      return (await import('./KPIWidget')).KPIWidget as React.ComponentType<WidgetRendererProps>
    case 'chart':    return (await import('./ChartWidget')).ChartWidget as React.ComponentType<WidgetRendererProps>
    case 'table':    return (await import('./TableWidget')).TableWidget as React.ComponentType<WidgetRendererProps>
    case 'forecast': return (await import('./ForecastWidget')).ForecastWidget as React.ComponentType<WidgetRendererProps>
    case 'insight':  return (await import('./InsightWidget')).InsightWidget as React.ComponentType<WidgetRendererProps>
  }
}
