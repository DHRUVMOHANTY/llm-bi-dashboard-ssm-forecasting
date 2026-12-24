'use client'

import { motion } from 'framer-motion'
import type { KpiSlideSchema, KpiItem, SlideTrend } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import type { SlideVisual } from '@/presentation_engine_v2/visual_cognition'
import { SlideAccentBar, SlideFooter } from './_chrome'
import { resolveConfidencePct } from '@/presentation_engine_v2/slide_composer'
import { ConfidenceBadge } from '@/presentation_engine_v2/slide_composer/ConfidenceBadge'

interface KPISlideProps {
  schema: KpiSlideSchema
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

function SparklineMini({ values, positive }: { values: number[]; positive: boolean }) {
  const min = Math.min(...values)
  const max = Math.max(...values)
  const range = max - min || 1
  const W = 100
  const H = 24
  const pts = values
    .map((v, i) => `${(i / (values.length - 1)) * W},${H - ((v - min) / range) * (H - 3) + 1.5}`)
    .join(' ')
  const color = positive ? '#22c55e' : '#ef4444'
  return (
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" style={{ width: '100%', height: 20, display: 'block' }}>
      <polyline points={pts} fill="none" stroke={color} strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

function KPICard({ kpi, theme: t, ds, delay, large = false }: { kpi: KpiItem; theme: SlideTheme; ds: DesignSystem; delay: number; large?: boolean }) {
  const trend = kpi.trend ?? 'neutral'
  const tc = TREND_COLORS[trend]
  const isPositive = trend === 'positive'

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay }}
      style={{
        backgroundColor: t.surface,
        border: `1px solid ${t.border}`,
        borderRadius: ds.radius.lg,
        padding: large ? '32px 36px' : '28px 28px',
        background: t.cardGradient,
        // Aurora: no top-accent stripe — trend is signalled by the change badge + sparkline.
        boxShadow: ds.shadow.card,
        flex: '0 0 auto',
        minWidth: 0,
        width: '100%',
        display: 'flex',
        flexDirection: 'column',
        gap: large ? 14 : 10,
      }}
    >
      {/* Label */}
      <span style={{ ...ds.type.label, fontSize: large ? 13 : 11, color: t.muted }}>
        {kpi.label}
      </span>

      {/* Value + Trend — Aurora numeric keystone: tabular mono, magnitude dominant, muted unit. */}
      <div className="flex items-start justify-between" style={{ gap: 8 }}>
        <span style={{
          ...(large ? ds.type.kpiValueLg : ds.type.kpiValue),
          fontFamily: "'JetBrains Mono', ui-monospace, monospace",
          fontVariantNumeric: 'tabular-nums',
          letterSpacing: '-0.015em',
          color: t.foreground,
        }}>
          {kpi.value}
          {kpi.unit && (
            <span style={{ fontSize: large ? 26 : 16, fontWeight: 400, marginLeft: 4, color: t.muted }}>
              {kpi.unit}
            </span>
          )}
        </span>

        {kpi.changePercent !== undefined && (
          <span
            style={{
              ...ds.type.caption,
              fontWeight: 600,
              fontVariantNumeric: 'tabular-nums',
              color: tc.color,
              backgroundColor: `${tc.color}15`,
              borderRadius: ds.radius.sm,
              padding: '4px 8px',
              whiteSpace: 'nowrap',
            }}
          >
            {tc.symbol} {Math.abs(kpi.changePercent).toFixed(1)}%
          </span>
        )}
      </div>

      {/* Context */}
      {kpi.context && (
        <span style={{ ...ds.type.caption, color: t.muted }}>
          {kpi.context}
        </span>
      )}

      {/* Sparkline */}
      {kpi.sparkline && kpi.sparkline.length > 2 && (
        <div style={{ marginTop: 4, opacity: 0.7 }}>
          <SparklineMini values={kpi.sparkline} positive={isPositive} />
        </div>
      )}
    </motion.div>
  )
}

export function KPISlide({ schema, theme: t, ds, vis, slideNumber, totalSlides }: KPISlideProps) {
  // Cognition density → card gap. Spacious snapshots breathe; compact decks pack in.
  const gap = schema.density === 'spacious' ? ds.space.sectionGap : schema.density === 'compact' ? 12 : ds.space.cardGap
  // Phase 62C — the slide's own governed confidence, when its title happens to match a metric
  // insight_graph tracked. Absent on most KPI cluster slides (a section title rarely names one
  // metric) — shown only when genuinely present, never estimated.
  const confidencePct = resolveConfidencePct(schema)
  return (
    <div
      className="absolute inset-0 flex flex-col"
      style={{ backgroundColor: 'transparent' }}
    >
      <SlideAccentBar ds={ds} theme={t} height={vis.accentBarH} />

      {/* Header */}
      <div style={{
        padding: `${ds.space.slideTop}px ${ds.space.slidePadX}px 20px`,
        display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 16,
      }}>
        <div>
          <motion.h2
            initial={{ opacity: 0, y: -12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4 }}
            style={{
              ...ds.type.h2,
              fontSize: Math.round(Number(ds.type.h2.fontSize) * vis.headingScale),
              color: t.foreground,
            }}
          >
            {schema.title}
          </motion.h2>
          {schema.subtitle && (
            <motion.p
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.4, delay: 0.1 }}
              style={{ ...ds.type.caption, color: t.muted, marginTop: 6 }}
            >
              {schema.subtitle}
            </motion.p>
          )}
        </div>
        {typeof confidencePct === 'number' && (
          <ConfidenceBadge ds={ds} t={t} pct={confidencePct} />
        )}
      </div>

      {/* KPI Cards */}
      {/* Phase 62B — a deck with only 1-2 KPIs previously rendered a single small fixed-size
          card centered in a mostly-blank canvas (`repeat(1,1fr)` sizes width, never height).
          Give these the same hero-scale treatment as the spotlight leader so the slide actually
          fills the canvas instead of floating one card in a void. */}
      {schema.kpis.length > 0 && schema.kpis.length <= 2 ? (
        <div
          className="flex-1"
          style={{
            padding: '0 64px 36px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: gap * 1.5,
          }}
        >
          {schema.kpis.map((kpi, i) => (
            <div key={kpi.label} style={{ flex: `0 1 ${schema.kpis.length === 2 ? '46%' : '62%'}`, minWidth: 0 }}>
              <KPICard kpi={kpi} theme={t} ds={ds} delay={0.15 + i * 0.1} large />
            </div>
          ))}
        </div>
      ) : schema.layout === 'spotlight' && schema.kpis.length > 1 ? (
        <div
          className="flex-1"
          style={{
            padding: '0 64px 36px',
            display: 'flex',
            flexDirection: 'column',
            gap,
            justifyContent: 'center',
          }}
        >
          {/* Hero KPI — the prioritized leader */}
          <KPICard key={schema.kpis[0].label} kpi={schema.kpis[0]} theme={t} ds={ds} delay={0.15} large />
          {/* Supporting KPIs */}
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: `repeat(${Math.min(schema.kpis.length - 1, 3)}, 1fr)`,
              gap,
            }}
          >
            {schema.kpis.slice(1, 4).map((kpi, i) => (
              <KPICard key={kpi.label} kpi={kpi} theme={t} ds={ds} delay={0.25 + i * 0.08} />
            ))}
          </div>
        </div>
      ) : (
        <div
          className="flex-1"
          style={{
            padding: '0 64px 36px',
            display: 'grid',
            gridTemplateColumns: `repeat(${Math.min(schema.kpis.length, 4)}, 1fr)`,
            gap,
            alignContent: 'center',
          }}
        >
          {schema.kpis.map((kpi, i) => (
            <KPICard key={kpi.label} kpi={kpi} theme={t} ds={ds} delay={0.15 + i * 0.08} />
          ))}
        </div>
      )}

      <SlideFooter ds={ds} theme={t} slideNumber={slideNumber} totalSlides={totalSlides} />
    </div>
  )
}
