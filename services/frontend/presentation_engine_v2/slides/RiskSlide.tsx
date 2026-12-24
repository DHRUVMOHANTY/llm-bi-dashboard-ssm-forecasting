'use client'

// DS V3 — Risk layout: the downside, stated plainly. Each risk is a card with a severity
// badge (high/moderate/low → danger/warning/muted) and an optional timeframe. Maps to
// NarrativeGraph.risks. Reads honestly: severity is shown, never softened.

import { motion } from 'framer-motion'
import { AlertTriangle } from 'lucide-react'
import type { RiskSlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import { SlideAccentBar, SlideFooter } from './_chrome'

interface Props {
  schema: RiskSlideSchema
  theme: SlideTheme
  ds: DesignSystem
  slideNumber: number
  totalSlides: number
}

function sevColor(sev: string | undefined, t: SlideTheme): string {
  if (sev === 'high') return t.danger
  if (sev === 'moderate') return t.warning
  return t.muted
}

export function RiskSlide({ schema, theme: t, ds, slideNumber, totalSlides }: Props) {
  return (
    <div className="absolute inset-0 flex flex-col" style={{ backgroundColor: 'transparent' }}>
      <SlideAccentBar ds={ds} theme={t} />
      <div style={{ padding: `${ds.space.slideTop}px ${ds.space.heroPadX}px 0`, flexShrink: 0 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <AlertTriangle size={22} style={{ color: t.danger }} />
          <h2 style={{ ...ds.type.h2, color: t.foreground }}>{schema.title}</h2>
        </div>
        {schema.subtitle && <p style={{ ...ds.type.caption, color: t.muted, marginTop: 8 }}>{schema.subtitle}</p>}
        <div style={{ marginTop: 14, width: 48, height: 3, background: t.accent, borderRadius: 2 }} />
      </div>

      <div className="flex-1" style={{ padding: `26px ${ds.space.heroPadX}px 0`, minHeight: 0, overflow: 'hidden' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          {schema.risks.slice(0, 4).map((r, i) => {
            const c = sevColor(r.severity, t)
            return (
              <motion.div
                key={i}
                initial={{ opacity: 0, x: -14 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ duration: 0.4, delay: 0.1 + i * 0.09 }}
                style={{
                  display: 'flex', gap: 16, alignItems: 'flex-start',
                  backgroundColor: t.surface, border: `1px solid ${t.border}`,
                  borderRadius: ds.radius.md,
                  padding: '16px 20px', boxShadow: ds.shadow.card,
                }}
              >
                <div style={{ flex: 1, minWidth: 0 }}>
                  <span style={{ ...ds.type.bodyStrong, color: t.foreground }}>{r.title}</span>
                  <p style={{ ...ds.type.caption, color: t.muted, marginTop: 5, lineHeight: 1.55 }}>{r.detail}</p>
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 6, flexShrink: 0 }}>
                  {r.severity && (
                    <span style={{
                      ...ds.type.label, color: c, background: `${c}1f`,
                      padding: '3px 9px', borderRadius: 999, textTransform: 'capitalize',
                    }}>{r.severity}</span>
                  )}
                  {r.timeframe && (
                    <span style={{ ...ds.type.caption, color: t.muted, opacity: 0.8 }}>{r.timeframe}</span>
                  )}
                </div>
              </motion.div>
            )
          })}
        </div>
      </div>

      <SlideFooter ds={ds} theme={t} slideNumber={slideNumber} totalSlides={totalSlides} />
    </div>
  )
}
