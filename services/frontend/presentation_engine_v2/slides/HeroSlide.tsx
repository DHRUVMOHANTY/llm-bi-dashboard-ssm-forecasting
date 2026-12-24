'use client'

import { motion } from 'framer-motion'
import type { HeroSlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import type { SlideVisual } from '@/presentation_engine_v2/visual_cognition'

interface HeroSlideProps {
  schema: HeroSlideSchema
  theme: SlideTheme
  ds: DesignSystem
  vis: SlideVisual
  slideNumber: number
  totalSlides: number
}

export function HeroSlide({ schema, theme: t, ds, vis, slideNumber, totalSlides }: HeroSlideProps) {
  return (
    <div
      className="absolute inset-0 overflow-hidden"
      style={{ background: 'transparent' }}
    >
      {/* Top accent bar — strength derives from the slide's visual hierarchy */}
      <div className="absolute top-0 left-0 right-0" style={{ height: Math.max(4, vis.accentBarH), background: t.accent }} />

      {/* Main content */}
      <div
        className="absolute inset-0 flex flex-col justify-center"
        style={{ paddingLeft: ds.space.heroPadX, paddingRight: ds.space.heroPadX, paddingBottom: 52 }}
      >
        {/* Pre-title accent line */}
        <motion.div
          initial={{ scaleX: 0, originX: 0 }}
          animate={{ scaleX: 1 }}
          transition={{ duration: 0.55, ease: 'easeOut' }}
          style={{
            width: 56,
            height: 4,
            borderRadius: 2,
            background: t.accent,
            marginBottom: 28,
          }}
        />

        {/* Title */}
        <motion.h1
          initial={{ opacity: 0, y: 28 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.12 }}
          style={{
            ...ds.type.h1,
            fontSize: Math.round(Number(ds.type.h1.fontSize) * vis.headingScale),
            color: t.foreground, marginBottom: 18, maxWidth: 860,
          }}
        >
          {schema.title}
        </motion.h1>

        {/* Subtitle */}
        {schema.subtitle && (
          <motion.p
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.22 }}
            style={{ ...ds.type.lead, color: t.foreground, opacity: 0.74, marginBottom: 14 }}
          >
            {schema.subtitle}
          </motion.p>
        )}

        {/* Description */}
        {schema.description && (
          <motion.p
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.32 }}
            style={{ ...ds.type.body, color: t.muted, maxWidth: 640, marginBottom: 48 }}
          >
            {schema.description}
          </motion.p>
        )}

        {/* Metadata row */}
        {(schema.company || schema.presenter || schema.date) && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.4, delay: 0.42 }}
            className="flex items-center"
            style={{ gap: 28, marginTop: schema.description ? 0 : 48 }}
          >
            {[schema.company, schema.presenter, schema.date]
              .filter(Boolean)
              .map((item, i) => (
                <div key={i} className="flex items-center" style={{ gap: 8 }}>
                  <div
                    style={{
                      width: 6,
                      height: 6,
                      borderRadius: '50%',
                      backgroundColor: t.accent,
                      opacity: 1 - i * 0.25,
                    }}
                  />
                  <span style={{ ...ds.type.caption, color: t.muted }}>
                    {item}
                  </span>
                </div>
              ))}
          </motion.div>
        )}
      </div>

      {/* Bottom brand strip */}
      <div
        className="absolute bottom-0 left-0 right-0 flex items-center justify-between"
        style={{
          padding: '0 48px',
          height: 52,
          borderTop: `1px solid ${t.border}`,
          backgroundColor: `${t.surface}cc`,
        }}
      >
        <span style={{ ...ds.type.micro, color: t.muted }}>
          {schema.company ?? 'AI BI Platform'}
        </span>
        <span style={{ ...ds.type.micro, color: t.muted, opacity: 0.5 }}>
          {slideNumber} / {totalSlides}
        </span>
      </div>
    </div>
  )
}
