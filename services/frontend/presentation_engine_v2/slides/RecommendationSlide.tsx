'use client'

import { motion } from 'framer-motion'
import type { RecommendationSlideSchema, Priority } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import { SlideAccentBar, SlideFooter } from './_chrome'

interface RecommendationSlideProps {
  schema: RecommendationSlideSchema
  theme: SlideTheme
  ds: DesignSystem
  slideNumber: number
  totalSlides: number
}

const PRIORITY_CONFIG: Record<Priority, { label: string; color: string; bg: string }> = {
  high:   { label: 'HIGH',   color: '#ef4444', bg: 'rgba(239,68,68,0.12)' },
  medium: { label: 'MED',    color: '#f59e0b', bg: 'rgba(245,158,11,0.12)' },
  low:    { label: 'LOW',    color: '#22c55e', bg: 'rgba(34,197,94,0.12)' },
}

export function RecommendationSlide({ schema, theme: t, ds, slideNumber, totalSlides }: RecommendationSlideProps) {
  return (
    <div
      className="absolute inset-0 flex flex-col"
      style={{ backgroundColor: 'transparent' }}
    >
      <SlideAccentBar ds={ds} theme={t} />

      {/* Header */}
      <div style={{ padding: `${ds.space.slideTop}px ${ds.space.slidePadX}px 16px`, flexShrink: 0 }}>
        <motion.h2
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          style={{ ...ds.type.h2, color: t.foreground }}
        >
          {schema.title}
        </motion.h2>
        {schema.subtitle && (
          <p style={{ ...ds.type.caption, color: t.muted, marginTop: 4 }}>
            {schema.subtitle}
          </p>
        )}
      </div>

      {/* Divider */}
      <div style={{ margin: '0 64px', height: 1, backgroundColor: t.border, flexShrink: 0 }} />

      {/* Recommendations */}
      <div
        style={{ flex: 1, padding: '20px 64px', display: 'flex', flexDirection: 'column', gap: 14, overflowY: 'hidden' }}
      >
        {schema.recommendations.slice(0, 4).map((rec, i) => {
          const pc = PRIORITY_CONFIG[rec.priority ?? 'medium']
          return (
            <motion.div
              key={i}
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.4, delay: 0.12 + i * 0.1 }}
              style={{
                display: 'flex',
                alignItems: 'flex-start',
                gap: 20,
                backgroundColor: t.surface,
                border: `1px solid ${t.border}`,
                borderRadius: ds.radius.md,
                padding: '18px 22px',
                background: t.cardGradient,
                boxShadow: ds.shadow.card,
                flex: 1,
              }}
            >
              {/* Index */}
              <span style={{ ...ds.type.index, color: t.accent, opacity: 0.35, minWidth: 36, paddingTop: 2 }}>
                {String(i + 1).padStart(2, '0')}
              </span>

              {/* Content */}
              <div style={{ flex: 1, minWidth: 0 }}>
                <div className="flex items-center" style={{ gap: 10, marginBottom: 6 }}>
                  <span style={{ ...ds.type.h3, fontSize: 16, color: t.foreground }}>
                    {rec.title}
                  </span>
                  {rec.priority && (
                    <span
                      style={{
                        ...ds.type.label,
                        fontSize: 10,
                        letterSpacing: '0.06em',
                        color: pc.color,
                        backgroundColor: pc.bg,
                        borderRadius: ds.radius.sm,
                        padding: '2px 8px',
                      }}
                    >
                      {pc.label}
                    </span>
                  )}
                </div>
                <p style={{ ...ds.type.caption, lineHeight: 1.65, color: t.muted }}>
                  {rec.description}
                </p>
                {(rec.impact || rec.effort) && (
                  <div className="flex items-center" style={{ gap: 12, marginTop: 8 }}>
                    {rec.impact && (
                      <span style={{ ...ds.type.micro, color: t.muted }}>
                        Impact:{' '}
                        <span style={{ color: t.foreground, opacity: 0.7 }}>{rec.impact}</span>
                      </span>
                    )}
                    {rec.effort && (
                      <span style={{ ...ds.type.micro, color: t.muted }}>
                        Effort:{' '}
                        <span style={{ color: t.foreground, opacity: 0.7 }}>{rec.effort}</span>
                      </span>
                    )}
                  </div>
                )}
              </div>
            </motion.div>
          )
        })}
      </div>

      <SlideFooter ds={ds} theme={t} slideNumber={slideNumber} totalSlides={totalSlides} height={36} />
    </div>
  )
}
