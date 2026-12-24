'use client'

// Phase 37.5.10 — the Decision Evidence slide. Sits immediately before the decision
// recommendation so the audience sees WHY before they see WHAT: the evidence chain, the
// confidence drivers and the key supporting signals. Honest — renders the "insufficient /
// unavailable" notes rather than inventing lineage.

import { motion } from 'framer-motion'
import { GitBranch, Link2, Gauge } from 'lucide-react'
import type { DecisionEvidenceSlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import { SlideAccentBar } from './_chrome'

interface Props {
  schema: DecisionEvidenceSlideSchema
  theme: SlideTheme
  ds: DesignSystem
  slideNumber: number
  totalSlides: number
}

export function DecisionEvidenceSlide({ schema, theme: t, ds }: Props) {
  const hasChain = schema.evidenceChain?.length > 0
  return (
    <div className="absolute inset-0 flex flex-col" style={{ backgroundColor: 'transparent' }}>
      <SlideAccentBar ds={ds} theme={t} />
      <div style={{ padding: `${ds.space.slideTop}px ${ds.space.slidePadX}px 8px`, flexShrink: 0 }}>
        <motion.h2 initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }} style={{ ...ds.type.h2, color: t.foreground }}>
          {schema.title}
        </motion.h2>
        {schema.subtitle && (
          <p style={{ ...ds.type.body, color: t.muted, marginTop: 4 }}>{schema.subtitle}</p>
        )}
      </div>

      <div className="flex-1 min-h-0 overflow-auto"
        style={{ padding: `8px ${ds.space.slidePadX}px ${ds.space.slidePadX}px`, color: t.foreground }}>
        {!schema.sufficient && (
          <p style={{ ...ds.type.body, color: t.muted, fontStyle: 'italic' }}>
            {schema.note || 'Insufficient evidence available.'}
          </p>
        )}

        {/* Evidence chain */}
        {hasChain && (
          <div className="mb-6">
            <Header icon={<GitBranch size={15} />} label="Evidence Chain" t={t} />
            <div className="flex flex-wrap items-center gap-2 mt-2">
              {schema.evidenceChain.map((step, i) => (
                <div key={i} className="flex items-center gap-2">
                  <span className="rounded-lg px-3 py-1.5 text-[14px] font-semibold"
                    style={{ background: `${t.accent}1a`, color: t.foreground }}>{step}</span>
                  {i < schema.evidenceChain.length - 1 && (
                    <span style={{ color: t.accent, fontWeight: 700 }}>→</span>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="grid gap-6 sm:grid-cols-2">
          {/* Key supporting signals */}
          {schema.evidenceItems?.length > 0 && (
            <div>
              <Header icon={<Link2 size={15} />} label="Key Supporting Signals" t={t} />
              <ul className="mt-2 space-y-1.5">
                {schema.evidenceItems.map((it, i) => (
                  <li key={i} className="flex gap-2 text-[14px]" style={{ color: t.foreground, opacity: 0.9 }}>
                    <span style={{ color: t.accent, fontWeight: 700 }}>{i + 1}.</span>{it}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Confidence drivers */}
          <div>
            <Header icon={<Gauge size={15} />} label="Confidence Drivers" t={t} />
            {schema.confidenceDrivers?.length > 0 ? (
              <div className="mt-2 space-y-2">
                {schema.confidenceDrivers.map((c, i) => (
                  <div key={i}>
                    <div className="flex justify-between text-[13px]" style={{ color: t.foreground, opacity: 0.85 }}>
                      <span>{c.source}</span><span className="tabular-nums font-semibold">{Math.round(c.value)}/100</span>
                    </div>
                    <div className="h-1.5 rounded-full mt-0.5" style={{ background: `${t.muted}33` }}>
                      <div className="h-full rounded-full"
                        style={{ width: `${Math.max(0, Math.min(100, c.value))}%`, background: t.accent }} />
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="mt-2 text-[13px] italic" style={{ color: t.muted }}>
                {schema.confidenceNote || 'Confidence source unavailable.'}
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

function Header({ icon, label, t }: { icon: React.ReactNode; label: string; t: SlideTheme }) {
  return (
    <div className="flex items-center gap-2" style={{ color: t.accent }}>
      {icon}
      <h3 className="text-[12px] font-semibold tracking-[-0.005em]" style={{ color: t.foreground, opacity: 0.8 }}>
        {label}
      </h3>
    </div>
  )
}
