'use client'

import { motion } from 'framer-motion'
import { CheckCircle2 } from 'lucide-react'
import type { SummarySlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import { SlideAccentBar, SlideFooter } from './_chrome'

interface SummarySlideProps {
  schema: SummarySlideSchema
  theme: SlideTheme
  ds: DesignSystem
  slideNumber: number
  totalSlides: number
}

export function SummarySlide({ schema, theme: t, ds, slideNumber, totalSlides }: SummarySlideProps) {
  const points: string[] = schema.points ?? []
  const conclusion: string | undefined = schema.conclusion
  const nextSteps: string[] = schema.nextSteps ?? []

  return (
    <div
      className="absolute inset-0 flex flex-col"
      style={{ backgroundColor: 'transparent' }}
    >
      <SlideAccentBar ds={ds} theme={t} />

      {/* Header */}
      <div style={{ padding: `44px ${ds.space.heroPadX}px 24px`, flexShrink: 0 }}>
        <motion.div
          initial={{ scaleX: 0, originX: 0 }}
          animate={{ scaleX: 1 }}
          transition={{ duration: 0.45, ease: 'easeOut' }}
          style={{ width: 48, height: 3, borderRadius: 2, background: t.accent, marginBottom: 18 }}
        />
        <motion.h2
          initial={{ opacity: 0, y: -12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          style={{ ...ds.type.h2, color: t.foreground }}
        >
          {schema.title}
        </motion.h2>
        {schema.subtitle && (
          <motion.p
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.4, delay: 0.1 }}
            style={{ ...ds.type.caption, color: t.muted, marginTop: 8 }}
          >
            {schema.subtitle}
          </motion.p>
        )}
      </div>

      {/* Points */}
      <div
        className="flex-1"
        style={{ padding: `0 ${ds.space.heroPadX}px`, display: 'flex', flexDirection: 'column', gap: 14, justifyContent: 'center' }}
      >
        {points.map((point, i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, x: -18 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.38, delay: 0.12 + i * 0.07 }}
            style={{
              display: 'flex',
              alignItems: 'flex-start',
              gap: 14,
              backgroundColor: t.surface,
              border: `1px solid ${t.border}`,
              borderRadius: ds.radius.md,
              padding: '16px 20px',
              boxShadow: ds.shadow.card,
            }}
          >
            <CheckCircle2
              size={18}
              style={{ color: t.accent, flexShrink: 0, marginTop: 2 }}
            />
            <span style={{ ...ds.type.bodyStrong, fontWeight: 400, lineHeight: 1.6, color: t.foreground, opacity: 0.9 }}>
              {point}
            </span>
          </motion.div>
        ))}
      </div>

      {/* Conclusion */}
      {conclusion && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.12 + points.length * 0.07 }}
          style={{
            margin: `12px ${ds.space.heroPadX}px 16px`,
            padding: '16px 22px',
            backgroundColor: `${t.accent}12`,
            border: `1px solid ${t.accent}28`,
            borderRadius: ds.radius.md,
            flexShrink: 0,
          }}
        >
          <p style={{ ...ds.type.caption, lineHeight: 1.65, color: t.foreground, opacity: 0.85 }}>
            {conclusion}
          </p>
        </motion.div>
      )}

      {/* Phase 62B — `nextSteps` was already typed on SummarySlideSchema but never rendered;
          shown as a compact chip row when the backend supplies it. */}
      {nextSteps.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.2 + points.length * 0.05 }}
          style={{ margin: `0 ${ds.space.heroPadX}px 16px`, display: 'flex', gap: 10, flexWrap: 'wrap', flexShrink: 0 }}
        >
          {nextSteps.slice(0, 4).map((step, i) => (
            <span key={i} style={{
              ...ds.type.caption, color: t.foreground, opacity: 0.9,
              backgroundColor: t.surface, border: `1px solid ${t.border}`,
              borderRadius: 999, padding: '6px 14px',
            }}>
              {step}
            </span>
          ))}
        </motion.div>
      )}

      <SlideFooter ds={ds} theme={t} slideNumber={slideNumber} totalSlides={totalSlides} />
    </div>
  )
}
