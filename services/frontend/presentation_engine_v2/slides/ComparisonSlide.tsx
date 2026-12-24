'use client'

// DS V3 — Comparison layout: two columns set against each other (before/after, us/them,
// option A/B). Each side can carry a headline value + supporting points + a tone tint.

import { motion } from 'framer-motion'
import type { ComparisonSlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import { SlideAccentBar, SlideFooter } from './_chrome'

interface Props {
  schema: ComparisonSlideSchema
  theme: SlideTheme
  ds: DesignSystem
  slideNumber: number
  totalSlides: number
}

function toneColor(tone: string | undefined, t: SlideTheme): string {
  if (tone === 'positive') return t.success
  if (tone === 'negative') return t.danger
  return t.accent
}

export function ComparisonSlide({ schema, theme: t, ds, slideNumber, totalSlides }: Props) {
  const side = (s: ComparisonSlideSchema['left'], i: number) => (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.45, delay: 0.12 + i * 0.1 }}
      style={{
        flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 16,
        backgroundColor: t.surface, border: `1px solid ${t.border}`,
        borderTop: `3px solid ${toneColor(s.tone, t)}`,
        borderRadius: ds.radius.lg, padding: '26px 26px 28px', boxShadow: ds.shadow.card,
      }}
    >
      <span style={{ ...ds.type.label, color: toneColor(s.tone, t), letterSpacing: '0.08em' }}>
        {s.label}
      </span>
      {s.value && (
        <span style={{ ...ds.type.h1, color: t.foreground, lineHeight: 1 }}>{s.value}</span>
      )}
      {s.points && s.points.length > 0 && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginTop: 2 }}>
          {s.points.map((p, j) => (
            <div key={j} style={{ display: 'flex', gap: 10, alignItems: 'flex-start' }}>
              <span style={{ marginTop: 8, width: 6, height: 6, borderRadius: 999,
                background: toneColor(s.tone, t), flexShrink: 0 }} />
              <p style={{ ...ds.type.caption, color: t.foreground, opacity: 0.9, lineHeight: 1.55 }}>{p}</p>
            </div>
          ))}
        </div>
      )}
    </motion.div>
  )

  return (
    <div className="absolute inset-0 flex flex-col" style={{ backgroundColor: 'transparent' }}>
      <SlideAccentBar ds={ds} theme={t} />
      <div style={{ padding: `${ds.space.slideTop}px ${ds.space.heroPadX}px 0`, flexShrink: 0 }}>
        <h2 style={{ ...ds.type.h2, color: t.foreground }}>{schema.title}</h2>
        {schema.subtitle && <p style={{ ...ds.type.caption, color: t.muted, marginTop: 8 }}>{schema.subtitle}</p>}
        <div style={{ marginTop: 14, width: 48, height: 3, background: t.accent, borderRadius: 2 }} />
      </div>

      <div className="flex-1 flex" style={{ padding: `28px ${ds.space.heroPadX}px 0`, gap: 24, alignItems: 'stretch', minHeight: 0 }}>
        {side(schema.left, 0)}
        <div style={{ display: 'flex', alignItems: 'center' }}>
          <span style={{ ...ds.type.label, color: t.muted, opacity: 0.6 }}>VS</span>
        </div>
        {side(schema.right, 1)}
      </div>

      {schema.verdict && (
        <div style={{ padding: `18px ${ds.space.heroPadX}px 0` }}>
          {/* The verdict is the conclusion — given weight by a full tinted callout, not a side-stripe. */}
          <div style={{
            backgroundColor: `${t.accent}10`,
            border: `1px solid ${t.accent}25`,
            borderRadius: ds.radius.md,
            padding: '14px 20px',
          }}>
            <p style={{ ...ds.type.bodyStrong, color: t.foreground }}>
              {schema.verdict}
            </p>
          </div>
        </div>
      )}

      <SlideFooter ds={ds} theme={t} slideNumber={slideNumber} totalSlides={totalSlides} />
    </div>
  )
}
