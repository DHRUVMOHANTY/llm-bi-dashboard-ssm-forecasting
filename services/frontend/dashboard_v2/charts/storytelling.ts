// ── Chart Storytelling ────────────────────────────────────────────────────────────
//
// Turns raw BI chart options into EDITORIAL charts by layering narrative overlays on
// top of an already-built EChartsOption: peak/trough callouts, a trend baseline, a
// "recent period" focus band, and a forecast glow.
//
// Lives in the shared chart layer so BOTH dashboards and presentations consume one
// implementation. Pure: never mutates its inputs. Intensity is driven by `cinematicLevel`
// — presentations pass each slide's visual-intent level (rich); dashboards pass a low,
// restrained level so dense interactive widgets stay clean.

import type { EChartsOption } from 'echarts'
import type { ChartThemeTokens } from './index'

const CARTESIAN = new Set(['line', 'bar', 'area', 'stacked_bar', 'bar_horizontal'])

interface ChartStoryOptions {
  chartType: string
  tokens: ChartThemeTokens
  /** 0–1 — how rich the storytelling. Presentations: slide cinematicLevel. Dashboards: ~0.3. */
  cinematicLevel?: number
  /** optional label rendered on the peak callout */
  peakLabel?: string
}

/** Layer editorial annotations onto a standard (cartesian) chart option. */
export function applyChartStory(
  option: EChartsOption,
  { chartType, tokens, cinematicLevel = 0.6, peakLabel }: ChartStoryOptions,
): EChartsOption {
  if (!CARTESIAN.has(chartType)) return option
  const series = ((option.series as any[]) ?? []).map((s) => ({ ...s }))
  if (!series.length) return option

  // Storytelling only makes sense for a SINGLE-series chart. On stacked bars, grouped
  // bars, or multi-line charts, a "peak" on one arbitrary series is meaningless and
  // looks odd — so those are left untouched.
  if (series.length > 1) return option

  const primary = series[0]
  if (!primary || !Array.isArray(primary.data)) return option

  const accent = tokens.palette[0]
  const low = tokens.axis
  const rich = cinematicLevel >= 0.55
  const len = primary.data.length

  // Peak (always) + trough (richer charts) — the two numbers the eye should catch.
  primary.markPoint = {
    symbol: 'pin',
    symbolSize: rich ? 46 : 38,
    label: { color: '#fff', fontSize: 10, fontWeight: 700, formatter: (p: any) => p.name },
    data: [
      { type: 'max', name: peakLabel ?? 'Peak', itemStyle: { color: accent, opacity: 0.95 } },
      ...(rich ? [{ type: 'min', name: 'Low', itemStyle: { color: low, opacity: 0.85 } }] : []),
    ],
    z: 10,
  }

  // Trend baseline — quiet dashed average line.
  primary.markLine = {
    silent: true,
    symbol: 'none',
    lineStyle: { color: tokens.axis, type: 'dashed', width: 1, opacity: 0.45 },
    label: { formatter: 'avg', position: 'insideEndTop', color: tokens.axis, fontSize: 10, opacity: 0.8 },
    data: [{ type: 'average', name: 'Avg' }],
  }

  // Focus band on the most-recent ~20% — "where we are now" (rich, line-like only).
  if (rich && primary.type === 'line' && len >= 5) {
    const start = Math.floor(len * 0.8)
    primary.markArea = {
      silent: true,
      itemStyle: { color: accent, opacity: 0.06 },
      data: [[{ xAxis: start }, { xAxis: len - 1 }]] as any,
    }
  }

  return { ...option, series }
}

interface ForecastStoryOptions {
  tokens: ChartThemeTokens
  cinematicLevel?: number
}

/** Add a soft glow to the forecast line + a peak callout on the projection. */
export function applyForecastGlow(
  option: EChartsOption,
  { tokens, cinematicLevel = 0.55 }: ForecastStoryOptions,
): EChartsOption {
  const series = ((option.series as any[]) ?? []).map((s) => ({ ...s }))
  const fs = series.find((s) => s.name === 'Forecast')
  if (!fs) return option

  const glow = tokens.palette[1] ?? tokens.palette[0]
  fs.lineStyle = {
    ...(fs.lineStyle ?? {}),
    shadowBlur: cinematicLevel >= 0.55 ? 14 : 8,
    shadowColor: glow,
  }
  // Peak of the projection — the headline of the forecast (keeps existing boundary markLine).
  fs.markPoint = {
    symbol: 'pin',
    symbolSize: 40,
    label: { color: '#fff', fontSize: 10, fontWeight: 700, formatter: 'Proj. peak' },
    data: [{ type: 'max', itemStyle: { color: glow, opacity: 0.95 } }],
    z: 10,
  }
  return { ...option, series }
}
