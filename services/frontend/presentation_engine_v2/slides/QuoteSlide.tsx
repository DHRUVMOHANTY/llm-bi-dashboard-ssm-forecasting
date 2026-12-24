'use client'

// DS V3 — Quote layout: one large editorial statement, full-bleed and centred. The deck's
// "breath" slide — a single idea the room should sit with. No header, no chrome clutter.
//
// HONESTY: this is the platform's own THESIS line (derived from a real implication/headline),
// NOT a sourced quotation. There is no attribution — a fabricated "— Someone" byline would imply
// an authority that does not exist. `context` is a neutral period label only.

import { motion } from 'framer-motion'
import type { QuoteSlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import { SlideFooter } from './_chrome'

interface Props {
  schema: QuoteSlideSchema
  theme: SlideTheme
  ds: DesignSystem
  slideNumber: number
  totalSlides: number
}

export function QuoteSlide({ schema, theme: t, ds, slideNumber, totalSlides }: Props) {
  return (
    <div className="absolute inset-0 flex flex-col items-center justify-center"
         style={{ backgroundColor: 'transparent', padding: `0 ${ds.space.heroPadX}px` }}>
      <div style={{ maxWidth: 980 }}>
        {/* oversized opening mark */}
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 0.18, scale: 1 }}
          transition={{ duration: 0.5 }}
          style={{ ...ds.type.display, color: t.accent, lineHeight: 0.7, marginBottom: -8 }}
        >
          “
        </motion.div>
        <motion.blockquote
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.55, delay: 0.12 }}
          style={{ ...ds.type.h1, color: t.foreground, lineHeight: 1.18, fontWeight: 600 }}
        >
          {schema.quote}
        </motion.blockquote>
        {schema.context && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.5, delay: 0.32 }}
            style={{ marginTop: 26, display: 'flex', alignItems: 'center', gap: 14 }}
          >
            <span style={{ width: 32, height: 2, background: t.accent, borderRadius: 2 }} />
            <span style={{ ...ds.type.caption, color: t.muted }}>{schema.context}</span>
          </motion.div>
        )}
      </div>
      <SlideFooter ds={ds} theme={t} slideNumber={slideNumber} totalSlides={totalSlides} />
    </div>
  )
}
