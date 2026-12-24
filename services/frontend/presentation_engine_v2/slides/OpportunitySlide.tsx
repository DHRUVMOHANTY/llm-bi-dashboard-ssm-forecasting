'use client'

// DS V3 — Opportunity layout: the upside, framed for action. Each opportunity is a card with
// an optional qualitative "potential" tag (never a fabricated number). Maps to
// NarrativeGraph.opportunities. The optimistic counterpart to the Risk slide.

import { motion } from 'framer-motion'
import { TrendingUp } from 'lucide-react'
import type { OpportunitySlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import { SlideAccentBar, SlideFooter } from './_chrome'

interface Props {
  schema: OpportunitySlideSchema
  theme: SlideTheme
  ds: DesignSystem
  slideNumber: number
  totalSlides: number
}

export function OpportunitySlide({ schema, theme: t, ds, slideNumber, totalSlides }: Props) {
  const accent = t.success
  return (
    <div className="absolute inset-0 flex flex-col" style={{ backgroundColor: 'transparent' }}>
      <SlideAccentBar ds={ds} theme={t} />
      <div style={{ padding: `${ds.space.slideTop}px ${ds.space.heroPadX}px 0`, flexShrink: 0 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <TrendingUp size={22} style={{ color: accent }} />
          <h2 style={{ ...ds.type.h2, color: t.foreground }}>{schema.title}</h2>
        </div>
        {schema.subtitle && <p style={{ ...ds.type.caption, color: t.muted, marginTop: 8 }}>{schema.subtitle}</p>}
        <div style={{ marginTop: 14, width: 48, height: 3, background: t.accent, borderRadius: 2 }} />
      </div>

      <div className="flex-1" style={{ padding: `26px ${ds.space.heroPadX}px 0`, minHeight: 0, overflow: 'hidden' }}>
        <div style={{
          display: 'grid', gap: 14,
          gridTemplateColumns: schema.opportunities.length > 2 ? 'repeat(2, minmax(0,1fr))' : '1fr',
        }}>
          {schema.opportunities.slice(0, 4).map((o, i) => (
            <motion.div
              key={i}
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: 0.1 + i * 0.09 }}
              style={{
                backgroundColor: t.surface, border: `1px solid ${t.border}`,
                borderTop: `3px solid ${accent}`, borderRadius: ds.radius.md,
                padding: '18px 20px 20px', boxShadow: ds.shadow.card,
                display: 'flex', flexDirection: 'column', gap: 8,
              }}
            >
              <span style={{ ...ds.type.bodyStrong, color: t.foreground }}>{o.title}</span>
              <p style={{ ...ds.type.caption, color: t.muted, lineHeight: 1.55, flex: 1 }}>{o.detail}</p>
              {o.potential && (
                <span style={{
                  ...ds.type.label, color: accent, background: `${accent}1c`,
                  padding: '4px 10px', borderRadius: 999, alignSelf: 'flex-start',
                }}>{o.potential}</span>
              )}
            </motion.div>
          ))}
        </div>
      </div>

      <SlideFooter ds={ds} theme={t} slideNumber={slideNumber} totalSlides={totalSlides} />
    </div>
  )
}
