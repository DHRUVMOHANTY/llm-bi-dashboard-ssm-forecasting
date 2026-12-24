'use client'

import { motion } from 'framer-motion'
import type { InsightSlideSchema, InsightSeverity } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import { SlideAccentBar, SlideFooter } from './_chrome'
import { resolveInsightComposition, hasComposition } from '@/presentation_engine_v2/slide_composer'
import { ComposedCard } from '@/presentation_engine_v2/slide_composer/ComposedCard'

interface InsightSlideProps {
  schema: InsightSlideSchema
  theme: SlideTheme
  ds: DesignSystem
  slideNumber: number
  totalSlides: number
}

const SEVERITY_CONFIG: Record<InsightSeverity, {
  label: string; color: string; bg: string; symbol: string
}> = {
  positive: { label: 'Positive', color: '#22c55e', bg: 'rgba(34,197,94,0.08)',   symbol: '↑' },
  negative: { label: 'Negative', color: '#ef4444', bg: 'rgba(239,68,68,0.08)',   symbol: '↓' },
  warning:  { label: 'Warning',  color: '#f59e0b', bg: 'rgba(245,158,11,0.08)', symbol: '⚠' },
  info:     { label: 'Info',     color: '#3b82f6', bg: 'rgba(59,130,246,0.08)', symbol: 'ℹ' },
}

export function InsightSlide({ schema, theme: t, ds, slideNumber, totalSlides }: InsightSlideProps) {
  // Defensive: some insight-typed slides (e.g. the entity root-cause slide) carry `highlights`
  // strings rather than a structured `insights` array. Never crash on a missing field.
  const fallback: InsightSlideSchema['insights'] =
    Array.isArray((schema as { highlights?: string[] }).highlights)
      ? (schema as { highlights?: string[] }).highlights!.map((h) => ({
          text: h, severity: 'info' as InsightSeverity }))
      : []
  const items = (Array.isArray(schema.insights) ? schema.insights : fallback)
    .filter((item) => item.text && item.text.trim())
    .slice(0, 4)
  // Phase 62C — the cluster's own "so what"/action (insight_graph.enrich_slides), shown once
  // below the observation cards — never fabricated per-card, never duplicated per-card.
  const composition = resolveInsightComposition(schema)

  return (
    <div
      className="absolute inset-0 flex flex-col"
      style={{ backgroundColor: 'transparent' }}
    >
      <SlideAccentBar ds={ds} theme={t} />

      {/* Header */}
      <div style={{ padding: `${ds.space.slideTop}px ${ds.space.slidePadX}px 16px`, flexShrink: 0 }}>
        <motion.h2
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          style={{ ...ds.type.h2, color: t.foreground }}
        >
          {schema.title}
        </motion.h2>
        {schema.subtitle && (
          <p style={{ ...ds.type.caption, color: t.muted, marginTop: 4 }}>
            {schema.subtitle}
          </p>
        )}
      </div>

      {/* 2×2 grid */}
      <div
        style={{
          flex: 1,
          padding: '0 64px 28px',
          display: 'grid',
          gridTemplateColumns: '1fr 1fr',
          gridAutoRows: 'min-content',
          gap: 16,
          minHeight: 0,
          alignContent: 'center',
        }}
      >
        {items.map((insight, i) => {
          const sev = insight.severity ?? 'info'
          const cfg = SEVERITY_CONFIG[sev]
          return (
            <motion.div
              key={i}
              initial={{ opacity: 0, scale: 0.96 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.4, delay: 0.1 + i * 0.08 }}
              style={{
                backgroundColor: t.surface,
                border: `1px solid ${t.border}`,
                borderRadius: ds.radius.lg,
                padding: '22px 24px',
                background: t.cardGradient,
                display: 'flex',
                flexDirection: 'column',
                gap: 12,
                boxShadow: ds.shadow.card,
              }}
            >
              {/* Badge row */}
              <div className="flex items-center" style={{ gap: 8 }}>
                <span style={{ fontFamily: t.fontBody, fontSize: 16, color: cfg.color, lineHeight: 1 }}>
                  {cfg.symbol}
                </span>
                <span
                  style={{
                    ...ds.type.label,
                    fontSize: 10,
                    color: cfg.color,
                    backgroundColor: cfg.bg,
                    borderRadius: ds.radius.sm,
                    padding: '2px 8px',
                  }}
                >
                  {cfg.label}
                </span>
              </div>

              {/* Text */}
              <p style={{ ...ds.type.bodyStrong, fontWeight: 400, lineHeight: 1.65, color: t.foreground, opacity: 0.88 }}>
                {insight.text}
              </p>

              {/* Tags */}
              {insight.tags && insight.tags.length > 0 && (
                <div className="flex flex-wrap" style={{ gap: 6, marginTop: 'auto' }}>
                  {insight.tags.map((tag) => (
                    <span
                      key={tag}
                      style={{
                        ...ds.type.micro,
                        fontSize: 10,
                        color: t.muted,
                        backgroundColor: `${t.muted}18`,
                        borderRadius: ds.radius.sm,
                        padding: '2px 8px',
                      }}
                    >
                      {tag}
                    </span>
                  ))}
                </div>
              )}
            </motion.div>
          )
        })}
      </div>

      {/* Phase 62C — the cluster's own business meaning / action, already computed
          (insight_graph.enrich_slides), shown once beneath the observations above. */}
      {hasComposition(composition) && (composition.businessImplication || composition.recommendation) && (
        <div style={{ padding: '0 64px 24px', display: 'flex', gap: 14, flexShrink: 0, flexWrap: 'wrap' }}>
          {composition.businessImplication && (
            <ComposedCard ds={ds} t={t} label="Business Meaning">
              {composition.businessImplication}
            </ComposedCard>
          )}
          {composition.recommendation && (
            <ComposedCard ds={ds} t={t} label="Action" accent>
              {composition.recommendation}
            </ComposedCard>
          )}
        </div>
      )}

      <SlideFooter ds={ds} theme={t} slideNumber={slideNumber} totalSlides={totalSlides} height={36} />
    </div>
  )
}
