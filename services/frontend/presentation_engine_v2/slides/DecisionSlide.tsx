'use client'

// Phase 29B.4 — the decision-first slide. Placed before the chart (evidence) slides so an
// executive sees Drivers → Risks → Recommendations → Forecast before any supporting chart.
// Reuses the shared DecisionLayerPanel so the deck, dashboard and memo tell the identical story.

import { motion } from 'framer-motion'
import type { DecisionSlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import { DecisionLayerPanel } from '@/shared/decision/DecisionLayerPanel'
import { SlideAccentBar } from './_chrome'

interface DecisionSlideProps {
  schema: DecisionSlideSchema
  theme: SlideTheme
  ds: DesignSystem
  slideNumber: number
  totalSlides: number
}

export function DecisionSlide({ schema, theme: t, ds }: DecisionSlideProps) {
  return (
    <div className="absolute inset-0 flex flex-col" style={{ backgroundColor: 'transparent' }}>
      <SlideAccentBar ds={ds} theme={t} />
      <div style={{ padding: `${ds.space.slideTop}px ${ds.space.slidePadX}px 12px`, flexShrink: 0 }}>
        <motion.h2 initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }} style={{ ...ds.type.h2, color: t.foreground }}>
          {schema.title}
        </motion.h2>
        {schema.subtitle && (
          <p style={{ ...ds.type.body, color: t.muted, marginTop: 4 }}>{schema.subtitle}</p>
        )}
      </div>
      <div className="flex-1 min-h-0 overflow-auto"
        style={{ padding: `0 ${ds.space.slidePadX}px ${ds.space.slidePadX}px` }}>
        <DecisionLayerPanel decision={schema.decision} />
      </div>
    </div>
  )
}
