'use client'

import { motion } from 'framer-motion'
import type { StatSlideSchema, SlideTrend } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import type { SlideVisual } from '@/presentation_engine_v2/visual_cognition'
import { SlideAccentBar, SlideFooter } from './_chrome'
import { resolveHeadline, resolveConfidencePct } from '@/presentation_engine_v2/slide_composer'
import { ConfidenceBadge } from '@/presentation_engine_v2/slide_composer/ConfidenceBadge'

interface StatSlideProps {
  schema: StatSlideSchema
  theme: SlideTheme
  ds: DesignSystem
  vis: SlideVisual
  slideNumber: number
  totalSlides: number
}

const TREND_COLORS: Record<SlideTrend, { color: string; symbol: string }> = {
  positive: { color: '#22c55e', symbol: '↑' },
  negative: { color: '#ef4444', symbol: '↓' },
  neutral:  { color: '#94a3b8', symbol: '→' },
}

// The storytelling climax: one giant number the executive must remember.
export function StatSlide({ schema, theme: t, ds, vis, slideNumber, totalSlides }: StatSlideProps) {
  const trend = schema.trend ?? 'neutral'
  const tc = TREND_COLORS[trend]
  const headline = resolveHeadline(schema) || 'Headline Metric'
  const confidencePct = resolveConfidencePct(schema)

  return (
    <div
      className="absolute inset-0 flex flex-col"
      style={{ background: 'transparent' }}
    >
      {/* Climax ambient glow — mood-tinted, intensity from cinematic level */}
      {vis.showGlow && (
        <div
          className="absolute pointer-events-none"
          style={{
            top: '12%', left: '50%', transform: 'translateX(-50%)',
            width: 820, height: 520, opacity: vis.glowOpacity,
            background: `radial-gradient(ellipse at center, ${vis.moodColor}, transparent 68%)`,
          }}
        />
      )}

      <SlideAccentBar ds={ds} theme={t} height={vis.accentBarH} />

      {/* Editorial kicker */}
      <div
        style={{
          padding: `${ds.space.slideTop}px ${ds.space.slidePadX}px 0`,
          display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12,
        }}
      >
        <motion.span
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          style={{ ...ds.type.kicker, color: t.accent }}
        >
          {headline}
        </motion.span>
        {typeof confidencePct === 'number' && (
          <ConfidenceBadge ds={ds} t={t} pct={confidencePct} />
        )}
      </div>

      {/* Centered giant number */}
      <div className="flex-1 flex flex-col items-center justify-center" style={{ padding: `0 ${ds.space.slidePadX}px`, minHeight: 0 }}>
        <motion.span
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.4, delay: 0.1 }}
          style={{ ...ds.type.label, fontSize: 18, color: t.muted, marginBottom: 12, textAlign: 'center' }}
        >
          {schema.label}
        </motion.span>

        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.5, delay: 0.15, ease: ds.motion.ease.out }}
          className="flex items-baseline justify-center"
          style={{ gap: 12 }}
        >
          <span
            style={{
              ...ds.type.display,
              fontSize: Math.round(Number(ds.type.display.fontSize) * vis.numberScale),
              // Aurora numeric keystone on the STAGE: a solid ink figure in tabular mono —
              // NOT gradient text (an absolute ban). Magnitude dominates; units stay muted.
              fontFamily: "'JetBrains Mono', ui-monospace, monospace",
              fontVariantNumeric: 'tabular-nums',
              letterSpacing: '-0.02em',
              color: t.foreground,
            }}
          >
            {schema.value}
          </span>
          {schema.unit && (
            <span style={{ ...ds.type.h1, fontWeight: 600, color: t.muted }}>
              {schema.unit}
            </span>
          )}
        </motion.div>

        {schema.change !== undefined && (
          <motion.span
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, delay: 0.3 }}
            style={{
              marginTop: 20,
              ...ds.type.bodyStrong,
              fontSize: 20,
              fontWeight: 700,
              fontVariantNumeric: 'tabular-nums',
              color: tc.color,
              backgroundColor: `${tc.color}18`,
              border: `1px solid ${tc.color}35`,
              borderRadius: ds.radius.md,
              padding: '8px 18px',
            }}
          >
            {tc.symbol} {Math.abs(schema.change).toFixed(1)}%
          </motion.span>
        )}

        {schema.context && (
          <motion.p
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.4, delay: 0.4 }}
            style={{ marginTop: 28, maxWidth: 720, textAlign: 'center', ...ds.type.lead, color: t.foreground, opacity: 0.82 }}
          >
            {schema.context}
          </motion.p>
        )}
      </div>

      {/* Supporting chips */}
      {schema.supporting && schema.supporting.length > 0 && (
        <div
          className="flex items-center justify-center flex-wrap"
          style={{ gap: 10, padding: '0 64px 16px' }}
        >
          {schema.supporting.map((s, i) => (
            <motion.span
              key={i}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.35, delay: 0.5 + i * 0.08 }}
              style={{
                ...ds.type.caption,
                color: t.muted,
                backgroundColor: t.surface,
                border: `1px solid ${t.border}`,
                borderRadius: ds.radius.sm,
                padding: '6px 12px',
              }}
            >
              {s}
            </motion.span>
          ))}
        </div>
      )}

      <SlideFooter ds={ds} theme={t} slideNumber={slideNumber} totalSlides={totalSlides} height={36} />
    </div>
  )
}
