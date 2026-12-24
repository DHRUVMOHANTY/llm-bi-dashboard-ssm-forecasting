'use client'

// Phase 37.10 — the leadership decision slide. Appears immediately before Key Takeaways so the
// deck closes on a decision: the recommended action, why, expected impact/downside, cost of
// inaction, confidence and supporting evidence. Reuses the shared LeadershipDecisionCard so the
// slide, dashboard and memo show the identical decision.

import { motion } from 'framer-motion'
import type { DecisionRecommendationSlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import { LeadershipDecisionCard } from '@/shared/decision/LeadershipDecisionCard'
import { SlideAccentBar } from './_chrome'

interface Props {
  schema: DecisionRecommendationSlideSchema
  theme: SlideTheme
  ds: DesignSystem
  slideNumber: number
  totalSlides: number
}

export function DecisionRecommendationSlide({ schema, theme: t, ds }: Props) {
  return (
    <div className="absolute inset-0 flex flex-col" style={{ backgroundColor: 'transparent' }}>
      <SlideAccentBar ds={ds} theme={t} />
      <div style={{ padding: `${ds.space.slideTop}px ${ds.space.slidePadX}px 12px`, flexShrink: 0 }}>
        <motion.h2 initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }} style={{ ...ds.type.h2, color: t.foreground }}>
          {schema.title}
        </motion.h2>
      </div>
      <div className="flex-1 min-h-0 overflow-auto"
        style={{ padding: `0 ${ds.space.slidePadX}px ${ds.space.slidePadX}px` }}>
        <LeadershipDecisionCard d={schema.leadershipDecision} />
      </div>
    </div>
  )
}
