'use client'

import { useMemo } from 'react'
import { motion } from 'framer-motion'
import ReactECharts from 'echarts-for-react'
import type { ChartSlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import type { SlideVisual } from '@/presentation_engine_v2/visual_cognition'
import { applyChartStory } from '@/presentation_engine_v2/chart_storytelling'
import { SlideAccentBar, SlideFooter } from './_chrome'
import { usePresentationControls } from '@/presentation_engine_v2/design_editor/controlsStore'
import type { ChartThemeTokens } from '@/dashboard_v2/charts'
import {
  buildLineOption, buildBarOption, buildAreaOption,
  buildDonutOption, buildStackedBarOption,
} from '@/dashboard_v2/charts'
import { resolveChartComposition, hasComposition, formatContributorValue, resolveHeadline } from '@/presentation_engine_v2/slide_composer'
import { ComposedCard, EvidenceList } from '@/presentation_engine_v2/slide_composer/ComposedCard'
import { ConfidenceBadge } from '@/presentation_engine_v2/slide_composer/ConfidenceBadge'

interface ChartSlideProps {
  schema: ChartSlideSchema
  theme: SlideTheme
  ds: DesignSystem
  vis: SlideVisual
  slideNumber: number
  totalSlides: number
}

export function ChartSlide({ schema, theme: t, ds, vis, slideNumber, totalSlides }: ChartSlideProps) {
  const storyOverlays = usePresentationControls((s) => s.storyOverlays)
  const tokens: ChartThemeTokens = useMemo(() => ({
    palette: t.chartPalette,
    grid: t.chartGrid,
    axis: t.chartAxis,
    tooltipBg: `${t.surface}f5`,
    tooltipBorder: `${t.accent}35`,
  }), [t])

  const hasData = Boolean(
    schema.computedData && (
      (schema.computedData.series && schema.computedData.series.length > 0) ||
      (schema.computedData.items && schema.computedData.items.length > 0)
    )
  )

  const option = useMemo(() => {
    if (!hasData) return null
    const d = schema.computedData as Parameters<typeof buildLineOption>[0]
    let built
    switch (schema.chartType) {
      case 'line':        built = buildLineOption(d, tokens, true); break
      case 'bar':         built = buildBarOption(d, tokens); break
      case 'stacked_bar': built = buildStackedBarOption(d, tokens); break
      case 'area':        built = buildAreaOption(d, tokens); break
      case 'donut':       built = buildDonutOption(d, tokens); break
      default:            built = buildLineOption(d, tokens, true)
    }
    // Editorial overlays — peak/trough callouts, trend baseline, recent-focus band.
    if (!storyOverlays) return built
    return applyChartStory(built, {
      chartType: schema.chartType,
      tokens,
      cinematicLevel: vis.cinematicLevel,
      peakLabel: schema.insight ? 'Peak' : undefined,
    })
  }, [schema.computedData, schema.chartType, schema.insight, tokens, hasData, vis.cinematicLevel, storyOverlays])

  const composition = useMemo(() => resolveChartComposition(schema), [schema])
  const hasSummary = Boolean(schema.summary || schema.insight || hasComposition(composition))
  const isFull = schema.layout === 'full'
  const isDistribution = schema.chartType === 'donut'
  // Cognition density → horizontal breathing room around the chart.
  const padX = schema.density === 'spacious' ? 76 : schema.density === 'compact' ? 40 : 56

  const chartEl = option ? (
    <ReactECharts
      key={schema.chartType}  // force a clean remount when the chart type is swapped in the editor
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
    <div
      className="flex items-center justify-center h-full"
      style={{ ...ds.type.caption, color: t.muted, fontStyle: 'italic' }}
    >
      Chart data not available
    </div>
  )

  return (
    <div
      className="absolute inset-0 flex flex-col"
      style={{ backgroundColor: 'transparent' }}
    >
      <SlideAccentBar ds={ds} theme={t} />

      {/* Header */}
      <div style={{ padding: '28px 56px 16px', flexShrink: 0, display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 16 }}>
        <div>
          <motion.h2
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4 }}
            style={{ ...ds.type.h2, color: t.foreground }}
          >
            {/* Phase 62C — the strategic headline already computed for this slide's own metric
                (insight_graph.enrich_slides), replacing a bare chart title. Falls back to the
                schema's own title, unchanged, when no narrative was stamped. */}
            {resolveHeadline(schema)}
          </motion.h2>
          {schema.subtitle && (
            <p style={{ ...ds.type.caption, color: t.muted, marginTop: 4 }}>
              {schema.subtitle}
            </p>
          )}
        </div>
        {typeof composition.confidencePct === 'number' && (
          <ConfidenceBadge ds={ds} t={t} pct={composition.confidencePct} />
        )}
      </div>

      {/* Content — FULL layout: full-bleed chart + caption strip */}
      {isFull ? (
        <div className="flex-1 flex flex-col" style={{ padding: `0 ${padX}px`, gap: 16, minHeight: 0 }}>
          <motion.div
            initial={{ opacity: 0, scale: 0.97 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.45, delay: 0.15 }}
            style={{
              flex: '1 1 auto',
              minHeight: 0,
              backgroundColor: t.surface,
              border: `1px solid ${t.border}`,
              borderRadius: ds.radius.lg,
              overflow: 'hidden',
              padding: 8,
              boxShadow: ds.shadow.panel,
            }}
          >
            {chartEl}
          </motion.div>

          {/* Phase 46C — the takeaway band is a chrome decision owned by the register: an
              analytical board/consulting deck stamps the so-what; a sparse keynote lets the
              headline carry it. Gated on ds.chrome.takeaway so it isn't a universal band. */}
          {hasSummary && ds.chrome.takeaway === 'band' && (
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: 0.3 }}
              className="flex items-center"
              style={{
                gap: 16,
                flexShrink: 0,
                backgroundColor: t.surface,
                border: `1px solid ${t.border}`,
                borderRadius: ds.radius.md,
                padding: '14px 20px',
              }}
            >
              <span style={{ ...ds.type.label, fontSize: 10, color: t.accent, whiteSpace: 'nowrap' }}>
                {schema.chartType.replace('_', ' ')}
              </span>
              <p style={{ ...ds.type.bodyStrong, fontWeight: 400, lineHeight: 1.5, color: t.foreground, opacity: 0.9 }}>
                {schema.insight || schema.summary}
              </p>
            </motion.div>
          )}

          {/* Phase 62B — the slide's own composed panels (business implication / recommendation /
              distribution contributors). Independent of the takeaway-band chrome setting above:
              this is the deck's real content filling the canvas, not decoration. */}
          {hasComposition(composition) && (
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: 0.32 }}
              style={{ display: 'flex', gap: 14, flexShrink: 0, flexWrap: 'wrap' }}
            >
              {isDistribution && composition.topContributor && (
                <ComposedCard ds={ds} t={t} label="Top Contributor">
                  {composition.topContributor.name} · {formatContributorValue(composition.topContributor.value)}
                </ComposedCard>
              )}
              {isDistribution && composition.lowestContributor && (
                <ComposedCard ds={ds} t={t} label="Lowest Contributor">
                  {composition.lowestContributor.name} · {formatContributorValue(composition.lowestContributor.value)}
                </ComposedCard>
              )}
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
        </div>
      ) : (
      /* Content — SPLIT layout: chart 60% + analysis panel 40% */
      <div className="flex-1 flex" style={{ padding: `0 ${padX}px`, gap: 24, minHeight: 0 }}>
        {/* Chart — takes 60% or full width */}
        <motion.div
          initial={{ opacity: 0, scale: 0.97 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.45, delay: 0.15 }}
          style={{
            flex: hasSummary ? '0 0 60%' : '1 1 auto',
            minWidth: 0,
            backgroundColor: t.surface,
            border: `1px solid ${t.border}`,
            borderRadius: ds.radius.lg,
            overflow: 'hidden',
            padding: 8,
            boxShadow: ds.shadow.panel,
          }}
        >
          {chartEl}
        </motion.div>

        {/* Summary panel — 40% */}
        {hasSummary && (
          <motion.div
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.45, delay: 0.25 }}
            style={{ flex: '0 0 38%', display: 'flex', flexDirection: 'column', gap: 16, overflowY: 'auto', minHeight: 0 }}
          >
            {(schema.summary || schema.insight || isDistribution) && (
              <div
                style={{
                  backgroundColor: t.surface,
                  border: `1px solid ${t.border}`,
                  borderRadius: ds.radius.lg,
                  padding: '24px 22px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 16,
                  boxShadow: ds.shadow.card,
                }}
              >
                {/* Distribution: the "so what" is who's biggest/smallest, stated first. */}
                {isDistribution && (composition.topContributor || composition.lowestContributor) && (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    <span style={{ ...ds.type.label, fontSize: 10, color: t.muted }}>Distribution</span>
                    {composition.topContributor && (
                      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12 }}>
                        <span style={{ ...ds.type.caption, color: t.muted }}>Top contributor</span>
                        <span style={{ ...ds.type.bodyStrong, color: t.foreground, fontWeight: 600 }}>
                          {composition.topContributor.name} · {formatContributorValue(composition.topContributor.value)}
                        </span>
                      </div>
                    )}
                    {composition.lowestContributor && (
                      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12 }}>
                        <span style={{ ...ds.type.caption, color: t.muted }}>Lowest contributor</span>
                        <span style={{ ...ds.type.bodyStrong, color: t.foreground, fontWeight: 600 }}>
                          {composition.lowestContributor.name} · {formatContributorValue(composition.lowestContributor.value)}
                        </span>
                      </div>
                    )}
                  </div>
                )}

                {schema.summary && (
                  <div>
                    <span style={{ ...ds.type.label, fontSize: 10, color: t.muted, display: 'block', marginBottom: 10 }}>
                      Analysis
                    </span>
                    <p style={{ ...ds.type.bodyStrong, fontWeight: 400, lineHeight: 1.75, color: t.foreground, opacity: 0.9 }}>
                      {schema.summary}
                    </p>
                  </div>
                )}

                {/* Chart type badge */}
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <span
                    style={{
                      ...ds.type.label,
                      fontSize: 10,
                      letterSpacing: '0.08em',
                      color: t.accent,
                      backgroundColor: `${t.accent}15`,
                      border: `1px solid ${t.accent}30`,
                      borderRadius: ds.radius.sm,
                      padding: '3px 10px',
                    }}
                  >
                    {schema.chartType.replace('_', ' ')}
                  </span>
                </div>

                {schema.insight && (
                  <div
                    style={{
                      backgroundColor: `${t.accent}10`,
                      border: `1px solid ${t.accent}25`,
                      borderRadius: ds.radius.sm,
                      padding: '14px 16px',
                    }}
                  >
                    <span style={{ ...ds.type.label, fontSize: 10, color: t.accent, display: 'block', marginBottom: 6 }}>
                      Key Insight
                    </span>
                    <p style={{ ...ds.type.caption, lineHeight: 1.6, color: t.foreground }}>
                      {schema.insight}
                    </p>
                  </div>
                )}
              </div>
            )}

            {/* Phase 62B — business implication + recommendation, already computed per-slide
                (Phase 31.2 narrative contract); shown as their own panels, not a thin bottom band. */}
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
      </div>
      )}

      <SlideFooter ds={ds} theme={t} slideNumber={slideNumber} totalSlides={totalSlides} height={36} />
    </div>
  )
}
