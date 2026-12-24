'use client'

// Phase 31.3 — dedicated section-divider layout. Act dividers (Situation / Complication /
// Resolution) are STRUCTURAL: a label + a headline + a hook. They are not content slides — no
// decision footer, no quality audit.
//
// Phase 62B: the backend's `_act_section_slide` (schema_assembler/presentation_builder.py) has
// long computed real per-act support — the act's own insight observations (`points`), its
// drivers (Complication), and its forecast outlook + recommendations (Resolution) — but nothing
// rendered them, so every divider showed only a centered kicker/headline/hook while the rest of
// the canvas sat blank. This composes those ALREADY-COMPUTED fields into a support panel beside
// the headline. Decks that don't carry them (older caches, the one-shot pipeline) fall back to
// exactly the original centered-only layout — nothing here is fabricated or required.

import type { ReactNode } from 'react'
import { motion } from 'framer-motion'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'

interface SectionRecommendation {
  action: string
  expectedImpact?: string
  urgency?: string
}

interface SectionSlideProps {
  schema: {
    label?: string
    headline?: string
    title?: string
    hook?: string
    points?: string[]
    drivers?: string[]
    forecastOutlook?: string
    forecastBase?: string
    recommendations?: SectionRecommendation[]
  }
  theme: SlideTheme
  ds: DesignSystem
  slideNumber: number
  totalSlides: number
}

export function SectionSlide({ schema, theme: t, ds }: SectionSlideProps) {
  const label = schema.label || ''
  const headline = schema.headline || schema.title || ''
  const hook = schema.hook || ''
  const points = (schema.points || []).filter(Boolean).slice(0, 3)
  const drivers = (schema.drivers || []).filter(Boolean).slice(0, 3)
  const recommendations = (schema.recommendations || []).filter((r) => r?.action).slice(0, 3)
  const forecast = schema.forecastOutlook || schema.forecastBase || ''

  const hasSupport = points.length > 0 || drivers.length > 0 || recommendations.length > 0 || Boolean(forecast)

  return (
    <div className="absolute inset-0 flex flex-col justify-center"
      style={{ padding: `0 ${ds.space.slidePadX}px` }}>
      <div className={hasSupport ? 'flex' : undefined} style={hasSupport ? { gap: 56, alignItems: 'center' } : undefined}>
        <div style={{ flex: hasSupport ? '0 0 52%' : '1 1 auto', minWidth: 0 }}>
          <div style={{ height: ds.accentBarH, width: 64, background: t.accent, marginBottom: 24 }} />
          {label && (
            <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4 }}
              style={{ ...ds.type.kicker, color: t.accent, textTransform: 'uppercase', letterSpacing: '0.18em', marginBottom: 12 }}>
              {label}
            </motion.div>
          )}
          {headline && (
            <motion.h2 initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5, delay: 0.05 }}
              style={{ ...ds.type.h1, color: t.foreground, maxWidth: hasSupport ? '100%' : '78%' }}>
              {headline}
            </motion.h2>
          )}
          {hook && (
            <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.5, delay: 0.15 }}
              style={{ ...ds.type.lead, color: t.muted, maxWidth: hasSupport ? '100%' : '64%', marginTop: 16 }}>
              {hook}
            </motion.p>
          )}
        </div>

        {hasSupport && (
          <motion.div
            initial={{ opacity: 0, x: 16 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.45, delay: 0.2 }}
            style={{ flex: '0 0 40%', display: 'flex', flexDirection: 'column', gap: 14 }}
          >
            {points.length > 0 && (
              <SupportCard ds={ds} t={t} label="What we see">
                {points.map((p, i) => <li key={i}>{p}</li>)}
              </SupportCard>
            )}
            {drivers.length > 0 && (
              <SupportCard ds={ds} t={t} label="Drivers">
                {drivers.map((d, i) => <li key={i}>{d}</li>)}
              </SupportCard>
            )}
            {forecast && (
              <SupportCard ds={ds} t={t} label="Outlook">
                <li style={{ listStyle: 'none', marginLeft: -20 }}>{forecast}</li>
              </SupportCard>
            )}
            {recommendations.length > 0 && (
              <SupportCard ds={ds} t={t} label="Recommended actions" accent>
                {recommendations.map((r, i) => (
                  <li key={i}>{r.action}{r.expectedImpact ? ` — ${r.expectedImpact}` : ''}</li>
                ))}
              </SupportCard>
            )}
          </motion.div>
        )}
      </div>
    </div>
  )
}

function SupportCard({ ds, t, label, accent, children }: {
  ds: DesignSystem; t: SlideTheme; label: string; accent?: boolean; children: ReactNode
}) {
  return (
    <div style={{
      backgroundColor: accent ? `${t.accent}0d` : t.surface,
      border: `1px solid ${accent ? `${t.accent}30` : t.border}`,
      borderRadius: ds.radius.md,
      padding: '14px 18px',
    }}>
      <span style={{ ...ds.type.label, fontSize: 10, color: accent ? t.accent : t.muted, display: 'block', marginBottom: 8 }}>
        {label}
      </span>
      <ul style={{ ...ds.type.caption, color: t.foreground, opacity: 0.9, margin: 0, paddingLeft: 20, lineHeight: 1.6, display: 'flex', flexDirection: 'column', gap: 6 }}>
        {children}
      </ul>
    </div>
  )
}
