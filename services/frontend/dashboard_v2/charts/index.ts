// ECharts option builders — all 11 chart types from dashboard_schema.md.
// Each builder is a pure function: (data, tokens) → EChartsOption.
// No React, no hooks, no side effects.

import type { EChartsOption } from 'echarts'
import type { ChartComputedData } from '@/shared/schema_types/dashboard'

// Editorial chart-storytelling overlays — shared by dashboards and presentations.
export { applyChartStory, applyForecastGlow } from './storytelling'

/** Full chart token set extracted from the active theme — passed by ChartWidget */
export interface ChartThemeTokens {
  palette: string[]
  grid: string
  axis: string
  tooltipBg: string
  tooltipBorder: string
}

// ── Shared defaults ───────────────────────────────────────────────────────────

function baseOption(t: ChartThemeTokens): Partial<EChartsOption> {
  return {
    color: t.palette,
    backgroundColor: 'transparent',
    tooltip: {
      backgroundColor: t.tooltipBg,
      borderColor: t.tooltipBorder,
      textStyle: { color: '#f0f0f0' },
    },
    legend: {
      textStyle: { color: t.axis },
      pageTextStyle: { color: t.axis },
    },
  }
}

// Aurora: axis tick labels render in tabular mono so figures read like the rest of the data
// tier. (ECharts paints to canvas and can't read CSS vars, so the family is explicit.)
const AXIS_MONO = "'JetBrains Mono', ui-monospace, monospace"

function axisBase(t: ChartThemeTokens) {
  return {
    axisLine: { lineStyle: { color: t.grid } },
    axisTick: { lineStyle: { color: t.grid } },
    axisLabel: { color: t.axis, fontFamily: AXIS_MONO, fontSize: 11 },
    splitLine: { lineStyle: { color: t.grid, type: 'dashed' as const } },
  }
}

function gridInset() {
  return { left: '2%', right: '4%', bottom: '8%', top: '12%', containLabel: true }
}

// ── Line ─────────────────────────────────────────────────────────────────────

export function buildLineOption(data: ChartComputedData, t: ChartThemeTokens, smooth = true): EChartsOption {
  const series = (data.series ?? []).map((s) => ({
    name: s.name,
    type: 'line' as const,
    data: s.data,
    smooth,
    symbolSize: 5,
    lineStyle: { width: 2 },
  }))
  return {
    ...baseOption(t),
    grid: gridInset(),
    tooltip: { ...baseOption(t).tooltip, trigger: 'axis' },
    legend: { ...baseOption(t).legend, show: series.length > 1 },
    xAxis: { type: 'category', data: data.categories ?? [], ...axisBase(t) },
    yAxis: { type: 'value', ...axisBase(t) },
    series,
  }
}

// ── Bar ───────────────────────────────────────────────────────────────────────

export function buildBarOption(data: ChartComputedData, t: ChartThemeTokens): EChartsOption {
  const series = (data.series ?? []).map((s) => ({
    name: s.name,
    type: 'bar' as const,
    data: s.data,
    barMaxWidth: 40,
    itemStyle: { borderRadius: [3, 3, 0, 0] },
  }))
  return {
    ...baseOption(t),
    grid: gridInset(),
    tooltip: { ...baseOption(t).tooltip, trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { ...baseOption(t).legend, show: series.length > 1 },
    xAxis: { type: 'category', data: data.categories ?? [], ...axisBase(t) },
    yAxis: { type: 'value', ...axisBase(t) },
    series,
  }
}

// ── Stacked Bar ───────────────────────────────────────────────────────────────

export function buildStackedBarOption(data: ChartComputedData, t: ChartThemeTokens): EChartsOption {
  const series = (data.series ?? []).map((s) => ({
    name: s.name,
    type: 'bar' as const,
    stack: 'total',
    data: s.data,
    barMaxWidth: 50,
    itemStyle: { borderRadius: [0, 0, 0, 0] },
  }))
  return {
    ...baseOption(t),
    grid: gridInset(),
    tooltip: { ...baseOption(t).tooltip, trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { ...baseOption(t).legend, show: true },
    xAxis: { type: 'category', data: data.categories ?? [], ...axisBase(t) },
    yAxis: { type: 'value', ...axisBase(t) },
    series,
  }
}

// ── Area ──────────────────────────────────────────────────────────────────────

export function buildAreaOption(data: ChartComputedData, t: ChartThemeTokens): EChartsOption {
  const series = (data.series ?? []).map((s, i) => ({
    name: s.name,
    type: 'line' as const,
    data: s.data,
    smooth: true,
    symbol: 'none',
    lineStyle: { width: 2 },
    areaStyle: { opacity: 0.15, color: t.palette[i % t.palette.length] },
  }))
  return {
    ...baseOption(t),
    grid: gridInset(),
    tooltip: { ...baseOption(t).tooltip, trigger: 'axis' },
    legend: { ...baseOption(t).legend, show: series.length > 1 },
    xAxis: { type: 'category', data: data.categories ?? [], ...axisBase(t), boundaryGap: false },
    yAxis: { type: 'value', ...axisBase(t) },
    series,
  }
}

// ── Pie ───────────────────────────────────────────────────────────────────────

export function buildPieOption(data: ChartComputedData, t: ChartThemeTokens): EChartsOption {
  return {
    ...baseOption(t),
    tooltip: { ...baseOption(t).tooltip, trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { ...baseOption(t).legend, orient: 'vertical', left: 'left' },
    series: [{
      type: 'pie',
      radius: ['0%', '70%'],
      center: ['55%', '50%'],
      data: data.items ?? [],
      label: { color: t.axis },
      itemStyle: { borderRadius: 4, borderWidth: 2, borderColor: 'transparent' },
      emphasis: { itemStyle: { shadowBlur: 12, shadowColor: 'rgba(0,0,0,0.5)' } },
    }],
  }
}

// ── Donut ─────────────────────────────────────────────────────────────────────

export function buildDonutOption(data: ChartComputedData, t: ChartThemeTokens): EChartsOption {
  return {
    ...baseOption(t),
    tooltip: { ...baseOption(t).tooltip, trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { ...baseOption(t).legend, orient: 'vertical', left: 'left' },
    series: [{
      type: 'pie',
      radius: ['45%', '70%'],
      center: ['55%', '50%'],
      data: data.items ?? [],
      label: { show: true, color: t.axis },
      itemStyle: { borderRadius: 6, borderWidth: 2, borderColor: 'transparent' },
      emphasis: { itemStyle: { shadowBlur: 12, shadowColor: 'rgba(0,0,0,0.5)' } },
    }],
  }
}

// ── Scatter ───────────────────────────────────────────────────────────────────

export function buildScatterOption(data: ChartComputedData, t: ChartThemeTokens): EChartsOption {
  const scatterData = (data.series ?? []).map((s, i) => ({
    name: s.name,
    type: 'scatter' as const,
    symbolSize: 8,
    data: s.data.map((v, idx) => [idx, v]),
    itemStyle: { color: t.palette[i % t.palette.length], opacity: 0.8 },
  }))
  return {
    ...baseOption(t),
    grid: gridInset(),
    tooltip: { ...baseOption(t).tooltip, trigger: 'item' },
    legend: { ...baseOption(t).legend, show: scatterData.length > 1 },
    xAxis: { type: 'value', ...axisBase(t) },
    yAxis: { type: 'value', ...axisBase(t) },
    series: scatterData,
  }
}

// ── Heatmap ───────────────────────────────────────────────────────────────────

export function buildHeatmapOption(data: ChartComputedData, t: ChartThemeTokens): EChartsOption {
  const xLabels = [...new Set((data.matrix ?? []).map((d) => d.x))]
  const yLabels = [...new Set((data.matrix ?? []).map((d) => d.y))]
  const heatData = (data.matrix ?? []).map((d) => [
    xLabels.indexOf(d.x), yLabels.indexOf(d.y), d.value,
  ])
  const values = (data.matrix ?? []).map((d) => d.value)
  const min = values.length ? Math.min(...values) : 0
  const max = values.length ? Math.max(...values) : 100
  return {
    ...baseOption(t),
    grid: { ...gridInset(), bottom: '15%' },
    tooltip: { ...baseOption(t).tooltip, trigger: 'item' },
    xAxis: { type: 'category', data: xLabels, ...axisBase(t), splitArea: { show: false } },
    yAxis: { type: 'category', data: yLabels, ...axisBase(t), splitArea: { show: false } },
    visualMap: {
      min, max, calculable: true, orient: 'horizontal', left: 'center', bottom: '2%',
      inRange: { color: [t.grid, t.palette[0]] },
      textStyle: { color: t.axis },
    },
    series: [{ type: 'heatmap', data: heatData, emphasis: { itemStyle: { shadowBlur: 10 } } }],
  }
}

// ── Treemap ───────────────────────────────────────────────────────────────────

export function buildTreemapOption(data: ChartComputedData, t: ChartThemeTokens): EChartsOption {
  return {
    ...baseOption(t),
    tooltip: { ...baseOption(t).tooltip, trigger: 'item' },
    series: [{
      type: 'treemap',
      data: (data.items ?? []).map((item, i) => ({
        name: item.name,
        value: item.value,
        itemStyle: { color: t.palette[i % t.palette.length] },
      })),
      label: { color: '#fff', fontSize: 12 },
      breadcrumb: { show: false },
    }],
  }
}

// ── Radar ─────────────────────────────────────────────────────────────────────

export function buildRadarOption(data: ChartComputedData, t: ChartThemeTokens): EChartsOption {
  return {
    ...baseOption(t),
    tooltip: { ...baseOption(t).tooltip, trigger: 'item' },
    radar: {
      indicator: data.indicators ?? [],
      axisLine: { lineStyle: { color: t.grid } },
      splitLine: { lineStyle: { color: t.grid } },
      axisName: { color: t.axis },
    },
    series: (data.series ?? []).map((s, i) => ({
      type: 'radar' as const,
      name: s.name,
      data: [{ value: s.data, name: s.name }],
      lineStyle: { color: t.palette[i % t.palette.length], width: 2 },
      areaStyle: { opacity: 0.1, color: t.palette[i % t.palette.length] },
    })),
  }
}

// ── Funnel ────────────────────────────────────────────────────────────────────

export function buildFunnelOption(data: ChartComputedData, t: ChartThemeTokens): EChartsOption {
  return {
    ...baseOption(t),
    tooltip: { ...baseOption(t).tooltip, trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    series: [{
      type: 'funnel',
      left: '10%', width: '80%', top: '5%', bottom: '5%',
      sort: 'descending',
      data: (data.items ?? []).map((item, i) => ({
        name: item.name,
        value: item.value,
        itemStyle: { color: t.palette[i % t.palette.length] },
      })),
      label: { color: t.axis },
    }],
  }
}

// ── Forecast (composite: historical + forecast + confidence band) ─────────────

export function buildForecastOption(
  historical: number[],
  forecast: number[],
  lower: number[],
  upper: number[],
  labels: string[] | undefined,
  t: ChartThemeTokens
): EChartsOption {
  // Trim history to last 90 points so the forecast segment occupies a
  // meaningful portion of the chart (otherwise 365 daily points squash
  // 24 forecast points into an invisible 6% at the right edge).
  const MAX_HIST = 90
  const trimStart = Math.max(0, historical.length - MAX_HIST)
  const histDisplay = historical.slice(trimStart)
  const histLen = histDisplay.length

  // Rebuild x-axis: trimmed history labels + future labels
  const histLabels = labels?.slice(trimStart, historical.length) ?? []
  const futureLabels = labels?.slice(historical.length) ?? []
  const xData = histLabels.length > 0 || futureLabels.length > 0
    ? [...histLabels, ...futureLabels]
    : Array.from({ length: histLen + forecast.length }, (_, i) =>
        i < histLen ? `t-${histLen - i}` : `+${i - histLen + 1}`
      )

  const [c1, c2] = [t.palette[0], t.palette[1] ?? t.palette[0]]

  // CI band: lower as invisible baseline, (upper−lower) stacked on top.
  // Correct ECharts pattern — avoids the previous bug of shading from y=0 to upper.
  const bandDelta = upper.map((u, i) => Math.max(0, u - (lower[i] ?? u)))

  return {
    ...baseOption(t),
    grid: gridInset(),
    tooltip: { ...baseOption(t).tooltip, trigger: 'axis' },
    legend: { ...baseOption(t).legend, show: true, data: ['Historical', 'Forecast'] },
    xAxis: { type: 'category', data: xData, ...axisBase(t) },
    yAxis: { type: 'value', ...axisBase(t) },
    series: [
      // Historical — solid line up to the boundary
      {
        name: 'Historical',
        type: 'line',
        data: [...histDisplay, ...Array(forecast.length).fill(null)],
        smooth: true,
        symbol: 'none',
        lineStyle: { color: c1, width: 2 },
        z: 3,
      },
      // Forecast — dashed line with dots, clearly distinct from historical
      {
        name: 'Forecast',
        type: 'line',
        data: [...Array(histLen).fill(null), ...forecast],
        smooth: false,
        symbol: 'circle',
        symbolSize: 5,
        lineStyle: { color: c2, width: 3, type: 'dashed' },
        itemStyle: { color: c2 },
        z: 4,
        // Vertical separator at the boundary between history and forecast
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { color: c2, type: 'solid', width: 1, opacity: 0.35 },
          label: {
            position: 'insideStartTop',
            formatter: 'Forecast →',
            color: c2,
            fontSize: 10,
            opacity: 0.7,
          },
          data: [{ xAxis: histLen - 0.5 }],
        },
      },
      // CI lower baseline — invisible, used only as stacking floor
      {
        name: 'Lower CI',
        type: 'line',
        data: [...Array(histLen).fill(null), ...lower],
        smooth: false,
        symbol: 'none',
        lineStyle: { opacity: 0 },
        areaStyle: { color: 'transparent' },
        stack: 'ci',
        silent: true,
        z: 1,
      },
      // CI band — (upper − lower) delta stacked on lower baseline
      {
        name: 'Upper CI',
        type: 'line',
        data: [...Array(histLen).fill(null), ...bandDelta],
        smooth: false,
        symbol: 'none',
        lineStyle: { opacity: 0 },
        areaStyle: { color: c2, opacity: 0.15 },
        stack: 'ci',
        silent: true,
        z: 2,
      },
    ],
  }
}
