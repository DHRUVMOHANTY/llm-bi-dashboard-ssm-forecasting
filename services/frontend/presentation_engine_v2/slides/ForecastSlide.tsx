'use client'

import { useMemo } from 'react'
import { motion } from 'framer-motion'
import { Loader2 } from 'lucide-react'
import ReactECharts from 'echarts-for-react'
import type { ForecastSlideSchema, SlideForecastData } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import type { SlideVisual } from '@/presentation_engine_v2/visual_cognition'
import { applyForecastGlow } from '@/presentation_engine_v2/chart_storytelling'
import { usePresentationControls } from '@/presentation_engine_v2/design_editor/controlsStore'
import type { ChartThemeTokens } from '@/dashboard_v2/charts'
import { buildForecastOption } from '@/dashboard_v2/charts'
import { useForecast } from '@/shared/hooks/useForecast'
import { SlideAccentBar, SlideFooter } from './_chrome'
import { resolveForecastComposition, hasComposition, resolveHeadline } from '@/presentation_engine_v2/slide_composer'
import { ComposedCard, EvidenceList } from '@/presentation_engine_v2/slide_composer/ComposedCard'
import { ConfidenceBadge } from '@/presentation_engine_v2/slide_composer/ConfidenceBadge'

interface ForecastSlideProps {
  schema: ForecastSlideSchema
  theme: SlideTheme
  ds: DesignSystem
  vis: SlideVisual
  slideNumber: number
  totalSlides: number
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

export function ForecastSlide({ schema, theme: t, ds, vis, slideNumber, totalSlides }: ForecastSlideProps) {
  const storyOverlays = usePresentationControls((s) => s.storyOverlays)
  const mockData = schema.computedData
  const historical = mockData?.historical ?? []
  // forecastDays is calendar days — convert to model steps (1 step ≈ 30 days for monthly data).
  // Capped at 12 to keep Mamba inference fast on RTX 3050 (≤1s per call at ≤12 steps).
  const horizon = mockData?.forecast?.length ||
    Math.min(Math.max(1, Math.round((schema.forecastDays ?? 180) / 30)), 12)

  const { data: liveResult, isFetching } = useForecast({
    widgetId: `slide_${schema.id}`,
    historical,
    horizon,
    targetColumn: schema.metric ?? 'value',
  })

  const displayData: SlideForecastData | null = useMemo(() => {
    if (!mockData) return null
    const historicalLabels = mockData.labels?.slice(0, historical.length) ?? []
    const futureLabels = buildFutureLabels(historicalLabels, horizon)
    const allLabels = [...historicalLabels, ...futureLabels]

    if (liveResult) {
      return {
        historical: mockData.historical,
        forecast: liveResult.forecast,
        lower: liveResult.lower,
        upper: liveResult.upper,
        anomalies: mockData.anomalies,
        labels: allLabels,
      }
    }
    return { ...mockData, labels: allLabels }
  }, [mockData, liveResult, historical.length, horizon])

  const tokens: ChartThemeTokens = useMemo(() => ({
    palette: t.chartPalette,
    grid: t.chartGrid,
    axis: t.chartAxis,
    tooltipBg: `${t.surface}f5`,
    tooltipBorder: `${t.accent}35`,
  }), [t])

  const option = useMemo(() => {
    if (!displayData) return null
    const built = buildForecastOption(
      displayData.historical,
      displayData.forecast,
      displayData.lower ?? [],
      displayData.upper ?? [],
      displayData.labels,
      tokens,
    )
    // Editorial forecast: soft glow on the projection + a peak callout.
    if (!storyOverlays) return built
    return applyForecastGlow(built, { tokens, cinematicLevel: vis.cinematicLevel })
  }, [displayData, tokens, vis.cinematicLevel, storyOverlays])

  const modelLabel = liveResult
    ? (liveResult.mamba_available ? 'mamba_ssm' : 'gru_fallback')
    : (schema.model ?? 'mamba_ssm')

  const composition = useMemo(() => resolveForecastComposition(schema), [schema])

  return (
    <div
      className="absolute inset-0 flex flex-col"
      style={{ backgroundColor: 'transparent' }}
    >
      <SlideAccentBar ds={ds} theme={t} />

      {/* Header */}
      <div
        style={{ padding: '24px 56px 12px', flexShrink: 0, display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between' }}
      >
        <div>
          <motion.h2
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4 }}
            style={{ ...ds.type.h2, color: t.foreground }}
          >
            {resolveHeadline(schema)}
          </motion.h2>
          {schema.subtitle && (
            <p style={{ ...ds.type.caption, color: t.muted, marginTop: 4 }}>
              {schema.subtitle}
            </p>
          )}
        </div>

        {/* Badges */}
        <div className="flex items-center" style={{ gap: 8, flexShrink: 0 }}>
          {typeof composition.confidencePct === 'number' && (
            <ConfidenceBadge ds={ds} t={t} pct={composition.confidencePct} />
          )}
          <span
            style={{
              ...ds.type.micro,
              fontWeight: 600,
              color: t.accent,
              backgroundColor: `${t.accent}18`,
              border: `1px solid ${t.accent}35`,
              borderRadius: ds.radius.sm,
              padding: '4px 10px',
              letterSpacing: '0.05em',
              display: 'flex',
              alignItems: 'center',
              gap: 6,
            }}
          >
            {isFetching && <Loader2 size={10} className="animate-spin" />}
            {isFetching ? 'training...' : modelLabel}
          </span>
          {schema.forecastDays && (
            <span
              style={{
                ...ds.type.micro,
                fontWeight: 600,
                color: t.muted,
                backgroundColor: t.surface,
                border: `1px solid ${t.border}`,
                borderRadius: ds.radius.sm,
                padding: '4px 10px',
              }}
            >
              +{schema.forecastDays}d forecast
            </span>
          )}
          {schema.confidenceInterval && (
            <span
              style={{
                ...ds.type.micro,
                color: t.muted,
                backgroundColor: t.surface,
                border: `1px solid ${t.border}`,
                borderRadius: ds.radius.sm,
                padding: '4px 10px',
              }}
            >
              95% CI
            </span>
          )}
          {liveResult && (
            <span
              style={{
                ...ds.type.micro,
                color: '#10b981',
                backgroundColor: 'rgba(16,185,129,0.1)',
                border: '1px solid rgba(16,185,129,0.25)',
                borderRadius: ds.radius.sm,
                padding: '4px 10px',
                display: 'flex',
                alignItems: 'center',
                gap: 5,
              }}
            >
              <span style={{ width: 6, height: 6, borderRadius: '50%', backgroundColor: '#10b981', display: 'inline-block' }} />
              live
            </span>
          )}
        </div>
      </div>

      {/* Divider */}
      <div style={{ margin: '0 56px', height: 1, backgroundColor: t.border, flexShrink: 0 }} />

      {/* Chart */}
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.15 }}
        style={{ flex: 1, padding: '12px 56px 8px', minHeight: 0 }}
      >
        {option ? (
          <ReactECharts
            option={option}
            notMerge
            lazyUpdate={false}
            style={{ height: '100%', width: '100%' }}
            opts={{
              renderer: 'canvas',
              devicePixelRatio: typeof window !== 'undefined' ? window.devicePixelRatio : 1,
            }}
          />
        ) : (
          <div className="flex items-center justify-center h-full" style={{ ...ds.type.caption, color: t.muted }}>
            No forecast data available
          </div>
        )}
      </motion.div>

      {/* Summary */}
      {schema.summary && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.4, delay: 0.3 }}
          style={{
            margin: '0 56px 12px',
            padding: '12px 18px',
            backgroundColor: `${t.accent}10`,
            border: `1px solid ${t.accent}25`,
            borderRadius: ds.radius.sm,
            flexShrink: 0,
          }}
        >
          <p style={{ ...ds.type.caption, lineHeight: 1.6, color: t.foreground, opacity: 0.88 }}>
            {schema.summary}
          </p>
        </motion.div>
      )}

      {/* Phase 62B — business implication + recommendation, already computed per-slide (Phase
          31.2 narrative contract). Fills the space below the chart that used to sit blank once
          the one-line summary above was shown (or absent). */}
      {hasComposition(composition) && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.35 }}
          style={{ margin: '0 56px 16px', display: 'flex', gap: 14, flexShrink: 0, flexWrap: 'wrap' }}
        >
          {composition.businessImplication && (
            <ComposedCard ds={ds} t={t} label="Business Implication">
              {composition.businessImplication}
            </ComposedCard>
          )}
          {composition.recommendation && (
            <ComposedCard ds={ds} t={t} label="Recommendation" accent>
              {composition.recommendation}
            </ComposedCard>
          )}
          {composition.evidenceList && composition.evidenceList.length > 0 && (
            <ComposedCard ds={ds} t={t} label="Evidence" block>
              <EvidenceList items={composition.evidenceList} />
            </ComposedCard>
          )}
        </motion.div>
      )}

      <SlideFooter ds={ds} theme={t} slideNumber={slideNumber} totalSlides={totalSlides} height={36} />
    </div>
  )
}
