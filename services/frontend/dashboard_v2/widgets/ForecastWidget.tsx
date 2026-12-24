'use client'

import React, { useMemo, useEffect, useState } from 'react'
import ReactECharts from 'echarts-for-react'
import { Loader2 } from 'lucide-react'
import { useTheme } from '@/shared/theme_engine/ThemeProvider'
import { Badge } from '@/shared/ui'
import { WidgetWrapper } from './WidgetWrapper'
import { buildForecastOption, applyForecastGlow, type ChartThemeTokens } from '../charts'
import type { ForecastWidgetSchema, ForecastComputedData } from '@/shared/schema_types/dashboard'

interface ForecastWidgetProps {
  schema: ForecastWidgetSchema
  animationIndex?: number
}

interface ForecastResult {
  forecast: number[]
  lower: number[]
  upper: number[]
  mamba_available: boolean
  model: string
}

const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']

function buildFutureLabels(historical: string[], horizon: number): string[] {
  const last = historical[historical.length - 1] ?? ''
  const monthIdx = MONTHS.findIndex(m => last.startsWith(m))
  if (monthIdx === -1) {
    return Array.from({ length: horizon }, (_, i) => `T+${i + 1}`)
  }
  const yearMatch = last.match(/'(\d{2})$/)
  let year = yearMatch ? 20 + parseInt(yearMatch[1]) : new Date().getFullYear()
  let idx = monthIdx
  return Array.from({ length: horizon }, () => {
    idx = (idx + 1) % 12
    if (idx === 0) year++
    return `${MONTHS[idx]}'${String(year).slice(2)}`
  })
}

// Use the Next.js proxy route — same-origin, no CORS, works in all environments
const FORECAST_URL = '/api/forecast'

export const ForecastWidget = React.memo(function ForecastWidget({ schema, animationIndex }: ForecastWidgetProps) {
  const { theme } = useTheme()
  const mockData = schema.computedData

  const historical = useMemo(() => mockData?.historical ?? [], [mockData])

  // Signature of the series VALUES (not just length) so a filtered subset with the
  // same number of periods but different values still re-triggers Mamba inference.
  const histSig = useMemo(() => {
    let sum = 0
    for (const v of historical) sum += v
    const first = historical[0] ?? 0
    const last = historical[historical.length - 1] ?? 0
    return `${historical.length}:${Math.round(sum)}:${Math.round(first)}:${Math.round(last)}`
  }, [historical])

  // Derive forecast horizon from forecastDays (calendar days → steps)
  const horizon = useMemo(() => {
    if ((mockData?.forecast?.length ?? 0) > 0) return mockData!.forecast!.length
    const fromDays = schema.forecastDays ? Math.max(1, Math.ceil(schema.forecastDays / 30)) : 6
    return Math.min(fromDays, 24)
  }, [mockData, schema.forecastDays])

  // Direct fetch — bypasses React Query to avoid any caching/enabled-flag issues
  const [liveResult, setLiveResult] = useState<ForecastResult | null>(null)
  const [isFetching, setIsFetching] = useState(false)
  const [fetchError, setFetchError] = useState<string | null>(null)

  // Server-provided forecast (Phase 22.5 slice 5) is the single source of truth — the
  // backend already ran the Mamba SSM and computed the confidence band. Use it directly
  // and skip the client call. Legacy CSV dashboards (no server forecast) still re-run Mamba.
  const hasServerForecast = (mockData?.forecast?.length ?? 0) > 0

  useEffect(() => {
    if (hasServerForecast) return
    if (historical.length < 4 || horizon < 1) return

    let cancelled = false
    setIsFetching(true)
    setFetchError(null)
    setLiveResult(null)   // drop the previous projection so the chart shows only the
                          // (filtered) history while Mamba retrains on the new series

    fetch(FORECAST_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        time_series: historical,
        horizon,
        target_column: schema.metric,
      }),
    })
      .then(r => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`)
        return r.json()
      })
      .then((data: ForecastResult) => {
        if (!cancelled) {
          setLiveResult(data)
          setIsFetching(false)
        }
      })
      .catch((err: Error) => {
        if (!cancelled) {
          setFetchError(err.message)
          setIsFetching(false)
        }
      })

    return () => { cancelled = true }
  // Re-run when the series values change (filtered subset), horizon, or metric.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [histSig, horizon, schema.metric, hasServerForecast])

  const displayData: ForecastComputedData | null = useMemo(() => {
    if (!mockData) return null
    const historicalLabels = mockData.labels?.slice(0, historical.length) ?? []
    const futureLabels = buildFutureLabels(historicalLabels, horizon)
    const allLabels = [...historicalLabels, ...futureLabels]

    if (liveResult && liveResult.forecast.length > 0) {
      return {
        historical: mockData.historical,
        forecast: liveResult.forecast,
        lower: liveResult.lower,
        upper: liveResult.upper,
        anomalies: mockData.anomalies ?? [],
        labels: allLabels,
      }
    }
    return { ...mockData, labels: allLabels }
  }, [mockData, liveResult, historical.length, horizon])

  const tokens: ChartThemeTokens = useMemo(() => ({
    palette: theme.chart.palette,
    grid: theme.chart.grid,
    axis: theme.chart.axis,
    tooltipBg: theme.chart.tooltipBg,
    tooltipBorder: theme.chart.tooltipBorder,
  }), [theme.chart])

  const option = useMemo(() => {
    if (!displayData) return null
    const built = buildForecastOption(
      displayData.historical,
      displayData.forecast ?? [],
      displayData.lower ?? [],
      displayData.upper ?? [],
      displayData.labels,
      tokens
    )
    // Editorial forecast: soft glow on the projection + a peak callout (restrained).
    return applyForecastGlow(built, { tokens, cinematicLevel: 0.4 })
  }, [displayData, tokens])

  // Phase 30 — prefer the standardized forecast metadata (Mamba SSM · 360 Days · 95%). Falls
  // back to legacy fields when an older schema (or a live client forecast) has no forecastMeta.
  const meta = schema.forecastMeta
  const modelLabel = meta?.model
    ?? (liveResult ? (liveResult.mamba_available ? 'Mamba SSM' : 'GRU fallback')
                   : (schema.model ?? 'Mamba SSM'))
  const horizonLabel = meta?.horizonLabel
    ?? (schema.forecastDays ? `${schema.forecastDays} Days` : null)
  const confidenceLabel = meta?.confidencePct != null ? `${meta.confidencePct}%` : null

  const headerRight = (
    <div className="flex items-center gap-1.5">
      <Badge variant="default" className="flex items-center gap-1 text-xs font-mono">
        {isFetching && <Loader2 size={10} className="animate-spin" />}
        {isFetching ? 'training...' : modelLabel}
      </Badge>
      {horizonLabel && (
        <Badge variant="secondary" className="text-xs">{horizonLabel}</Badge>
      )}
      {confidenceLabel && (
        <Badge variant="secondary" className="text-xs">{confidenceLabel}</Badge>
      )}
      {liveResult && !isFetching && (
        <span className="flex items-center gap-1 text-xs text-emerald-500/80">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse inline-block" />
          live
        </span>
      )}
      {fetchError && (
        <span className="text-xs text-destructive font-mono">{fetchError}</span>
      )}
    </div>
  )

  return (
    <WidgetWrapper
      title={schema.title ?? `${schema.metric} Forecast`}
      animationIndex={animationIndex}
      headerRight={headerRight}
      noPadding
    >
      {!displayData || !option ? (
        <div className="flex items-center justify-center h-full text-muted-foreground text-xs">
          No forecast data available
        </div>
      ) : (
        <ReactECharts
          option={option}
          notMerge
          lazyUpdate={false}
          style={{ height: '100%', width: '100%' }}
          opts={{ renderer: 'canvas', devicePixelRatio: typeof window !== 'undefined' ? window.devicePixelRatio : 1 }}
        />
      )}
    </WidgetWrapper>
  )
})
