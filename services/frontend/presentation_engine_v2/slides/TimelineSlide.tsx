'use client'

// DS V3 — Timeline layout: an ordered sequence of milestones (history, roadmap, rollout).
// A vertical spine with dated nodes; each node carries a label + optional detail and tone.
//
// ⚠ SHELVED FROM AUTO-GENERATION (see TimelineSlideSchema). The system has no temporal
// change-point detection, so auto-built milestones would be invented. MANUAL/editorial use only.

import { motion } from 'framer-motion'
import type { TimelineSlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import { SlideAccentBar, SlideFooter } from './_chrome'

interface Props {
  schema: TimelineSlideSchema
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

export function TimelineSlide({ schema, theme: t, ds, slideNumber, totalSlides }: Props) {
  return (
    <div className="absolute inset-0 flex flex-col" style={{ backgroundColor: 'transparent' }}>
      <SlideAccentBar ds={ds} theme={t} />
      <div style={{ padding: `${ds.space.slideTop}px ${ds.space.heroPadX}px 0`, flexShrink: 0 }}>
        <h2 style={{ ...ds.type.h2, color: t.foreground }}>{schema.title}</h2>
        {schema.subtitle && <p style={{ ...ds.type.caption, color: t.muted, marginTop: 8 }}>{schema.subtitle}</p>}
        <div style={{ marginTop: 14, width: 48, height: 3, background: t.accent, borderRadius: 2 }} />
      </div>

      <div className="flex-1" style={{ padding: `30px ${ds.space.heroPadX}px 0`, minHeight: 0, overflow: 'hidden' }}>
        <div style={{ position: 'relative', paddingLeft: 28 }}>
          {/* spine */}
          <div style={{ position: 'absolute', left: 5, top: 4, bottom: 8, width: 2, background: t.border }} />
          <div style={{ display: 'flex', flexDirection: 'column', gap: 22 }}>
            {schema.events.slice(0, 6).map((e, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, x: 16 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ duration: 0.4, delay: 0.1 + i * 0.09 }}
                style={{ position: 'relative' }}
              >
                <span style={{
                  position: 'absolute', left: -28, top: 2, width: 12, height: 12, borderRadius: 999,
                  background: t.background, border: `3px solid ${toneColor(e.tone, t)}`,
                }} />
                <div style={{ display: 'flex', alignItems: 'baseline', gap: 12 }}>
                  <span style={{ ...ds.type.label, color: toneColor(e.tone, t), flexShrink: 0 }}>{e.when}</span>
                  <span style={{ ...ds.type.bodyStrong, color: t.foreground }}>{e.label}</span>
                </div>
                {e.detail && (
                  <p style={{ ...ds.type.caption, color: t.muted, marginTop: 4, lineHeight: 1.55 }}>{e.detail}</p>
                )}
              </motion.div>
            ))}
          </div>
        </div>
      </div>

      <SlideFooter ds={ds} theme={t} slideNumber={slideNumber} totalSlides={totalSlides} />
    </div>
  )
}
