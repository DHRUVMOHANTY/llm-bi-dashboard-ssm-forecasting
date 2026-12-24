'use client'

import React, { useMemo } from 'react'
import ReactECharts from 'echarts-for-react'
import { useTheme } from '@/shared/theme_engine/ThemeProvider'
import { useDashboardControls } from '@/dashboard_v2/design/dashboardControls'
import { getDashboardVisualMode } from '@/dashboard_v2/design/visualModes'
import { WidgetWrapper } from './WidgetWrapper'
import {
  buildLineOption, buildBarOption, buildStackedBarOption, buildAreaOption,
  buildPieOption, buildDonutOption, buildScatterOption,
  buildHeatmapOption, buildTreemapOption, buildRadarOption, buildFunnelOption,
  applyChartStory,
  type ChartThemeTokens,
} from '../charts'
import { ChevronRight } from 'lucide-react'
import type { ChartWidgetSchema, ChartComputedData, ChartType } from '@/shared/schema_types/dashboard'

interface ChartWidgetProps {
  schema: ChartWidgetSchema
  animationIndex?: number
  // Cross-filter: categorical charts emit a {dimension, value} selection on click.
  onSelect?: (dimension: string, value: string) => void
  activeValue?: string | null
  // Drill awareness (Phase 22.5 slice 7): the next level this chart's dimension drills into.
  drillHint?: { child: string; path: string } | null
}

// Charts whose x-axis is a discrete dimension can drive a cross-filter.
const CROSSFILTER_TYPES = new Set<ChartType>(['bar', 'stacked_bar', 'donut', 'pie', 'treemap', 'funnel'])

function buildOption(
  chartType: ChartType,
  data: ChartComputedData,
  tokens: ChartThemeTokens,
  schema: ChartWidgetSchema
) {
  switch (chartType) {
    case 'line':        return buildLineOption(data, tokens, schema.style?.smoothLines ?? true)
    case 'bar':         return buildBarOption(data, tokens)
    case 'stacked_bar': return buildStackedBarOption(data, tokens)
    case 'area':        return buildAreaOption(data, tokens)
    case 'pie':         return buildPieOption(data, tokens)
    case 'donut':       return buildDonutOption(data, tokens)
    case 'scatter':     return buildScatterOption(data, tokens)
    case 'heatmap':     return buildHeatmapOption(data, tokens)
    case 'treemap':     return buildTreemapOption(data, tokens)
    case 'radar':       return buildRadarOption(data, tokens)
    case 'funnel':      return buildFunnelOption(data, tokens)
    default:            return buildLineOption(data, tokens, true)
  }
}

export const ChartWidget = React.memo(function ChartWidget({ schema, animationIndex, onSelect, activeValue, drillHint }: ChartWidgetProps) {
  const { theme } = useTheme()
  // Visual mode sets chart storytelling intensity (executive richer, operational minimal).
  const visualMode = useDashboardControls((s) => s.visualMode)
  const storyOverlays = useDashboardControls((s) => s.storyOverlays)
  const storyLevel = getDashboardVisualMode(visualMode).storyLevel

  const canCrossfilter = Boolean(onSelect && schema.xAxis && CROSSFILTER_TYPES.has(schema.chartType))

  const onEvents = useMemo(
    () =>
      canCrossfilter
        ? {
            click: (params: { name?: string }) => {
              if (schema.xAxis && params?.name != null) onSelect!(schema.xAxis, String(params.name))
            },
          }
        : undefined,
    [canCrossfilter, onSelect, schema.xAxis],
  )

  const tokens: ChartThemeTokens = useMemo(() => ({
    palette: theme.chart.palette,
    grid: theme.chart.grid,
    axis: theme.chart.axis,
    tooltipBg: theme.chart.tooltipBg,
    tooltipBorder: theme.chart.tooltipBorder,
  }), [theme.chart])

  const data: ChartComputedData = schema.computedData ?? {}

  const option = useMemo(
    () => {
      const built = buildOption(schema.chartType, data, tokens, schema)
      if (!storyOverlays) return built
      // Restrained editorial overlays for dense interactive widgets:
      // peak callout + trend baseline only (no trough / focus band — that's a low
      // cinematicLevel). No-ops for non-cartesian charts (donut/pie/heatmap/…).
      return applyChartStory(built, {
        chartType: schema.chartType,
        tokens,
        cinematicLevel: storyLevel,
      })
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [schema.chartType, tokens, schema.computedData, storyLevel, storyOverlays]
  )

  const isEmpty = !data.series?.length && !data.items?.length && !data.matrix?.length

  return (
    <WidgetWrapper
      title={schema.title}
      animationIndex={animationIndex}
      loading={false}
      noPadding
      headerRight={drillHint ? (
        <span
          title={`Drill: ${drillHint.path}`}
          className="flex items-center gap-0.5 text-[10px] text-muted-foreground/80 px-1.5 py-0.5 rounded-full border border-border/60 bg-muted/20"
        >
          <ChevronRight size={10} className="opacity-70" />
          {drillHint.child}
        </span>
      ) : undefined}
    >
      {isEmpty ? (
        <EmptyChartState />
      ) : (
        <div className="relative h-full w-full">
          {activeValue && (
            <div className="absolute top-2 right-2 z-10 text-[10px] px-2 py-0.5 rounded-full bg-violet-500/20 text-violet-300 border border-violet-500/30 pointer-events-none">
              {activeValue}
            </div>
          )}
          <ReactECharts
            // Remount on chart-type change — echarts reuses its instance and leaves the
            // previous chart's axes/series behind when only setOption is called (e.g.
            // bar→line, or a freshly-inserted chart), so the chart appears "unchanged".
            // A fresh key forces a clean canvas. (Mirror of the presentation ChartSlide fix.)
            key={schema.chartType}
            option={option}
            notMerge        // full option replacement on every change — prevents palette pollution
            lazyUpdate={false}
            onEvents={onEvents}
            style={{ height: '100%', width: '100%', cursor: canCrossfilter ? 'pointer' : 'default' }}
            opts={{ renderer: 'canvas', devicePixelRatio: typeof window !== 'undefined' ? window.devicePixelRatio : 1 }}
          />
        </div>
      )}
    </WidgetWrapper>
  )
})

function EmptyChartState() {
  return (
    <div className="flex items-center justify-center h-full text-muted-foreground text-xs">
      No data available
    </div>
  )
}
