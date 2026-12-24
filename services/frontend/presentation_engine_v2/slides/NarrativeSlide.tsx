'use client'

import { motion } from 'framer-motion'
import type { NarrativeSlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import { SlideAccentBar, SlideFooter } from './_chrome'

interface NarrativeSlideProps {
  schema: NarrativeSlideSchema
  theme: SlideTheme
  ds: DesignSystem
  slideNumber: number
  totalSlides: number
}

export function NarrativeSlide({ schema, theme: t, ds, slideNumber, totalSlides }: NarrativeSlideProps) {
  const hasHighlights = schema.highlights && schema.highlights.length > 0

  return (
    <div
      className="absolute inset-0 flex flex-col"
      style={{ backgroundColor: 'transparent' }}
    >
      <SlideAccentBar ds={ds} theme={t} />

      {/* Header */}
      <div style={{ padding: `${ds.space.slideTop}px ${ds.space.heroPadX}px 0`, flexShrink: 0 }}>
        <motion.h2
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          style={{ ...ds.type.h2, color: t.foreground }}
        >
          {schema.title}
        </motion.h2>
        <div style={{ marginTop: 14, width: 48, height: 3, background: t.accent, borderRadius: 2 }} />
      </div>

      {/* Content */}
      <div
        className="flex-1 flex"
        style={{ padding: `28px ${ds.space.heroPadX}px 0`, gap: 48, alignItems: 'flex-start', minHeight: 0 }}
      >
        {/* Left: Quote + Body */}
        <div style={{ flex: hasHighlights ? '0 0 55%' : '1', minWidth: 0 }}>
          {schema.quote && (
            <motion.blockquote
              initial={{ opacity: 0, x: -16 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.5, delay: 0.12 }}
              style={{
                position: 'relative',
                paddingLeft: 24,
                marginBottom: 28,
              }}
            >
              {/* Editorial pull-quote: a hanging quotation mark, not a side-stripe accent. */}
              <span aria-hidden style={{
                position: 'absolute', left: -6, top: -26, fontSize: 72, lineHeight: 1,
                fontFamily: t.fontHeading, color: t.accent, opacity: 0.16, userSelect: 'none',
              }}>
                &ldquo;
              </span>
              <p style={{ ...ds.type.quote, fontStyle: 'italic', color: t.foreground }}>
                "{schema.quote}"
              </p>
              {schema.author && (
                <span style={{ ...ds.type.caption, color: t.accent, marginTop: 8, display: 'block' }}>
                  — {schema.author}
                </span>
              )}
            </motion.blockquote>
          )}

          {schema.text && schema.text.length > 10 ? (
            <motion.p
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45, delay: 0.22 }}
              style={{ ...ds.type.lead, color: t.foreground, opacity: 0.88 }}
            >
              {schema.text}
            </motion.p>
          ) : hasHighlights ? null : (
            <p style={{ ...ds.type.caption, color: t.muted, fontStyle: 'italic' }}>
              Narrative analysis is being assembled from the underlying data.
            </p>
          )}
        </div>

        {/* Right: Highlights */}
        {hasHighlights && (
          <div style={{ flex: '0 0 40%', display: 'flex', flexDirection: 'column', gap: 14 }}>
            {schema.highlights!.map((point, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, x: 16 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ duration: 0.4, delay: 0.2 + i * 0.08 }}
                style={{
                  backgroundColor: t.surface,
                  border: `1px solid ${t.border}`,
                  borderRadius: ds.radius.md,
                  padding: '14px 18px',
                  display: 'flex',
                  alignItems: 'flex-start',
                  gap: 12,
                  boxShadow: ds.shadow.card,
                }}
              >
                <span style={{ ...ds.type.h3, color: t.accent, minWidth: 28 }}>
                  {String(i + 1).padStart(2, '0')}
                </span>
                <p style={{ ...ds.type.caption, lineHeight: 1.6, color: t.foreground, opacity: 0.9 }}>
                  {point}
                </p>
              </motion.div>
            ))}
          </div>
        )}
      </div>

      <SlideFooter ds={ds} theme={t} slideNumber={slideNumber} totalSlides={totalSlides} />
    </div>
  )
}
