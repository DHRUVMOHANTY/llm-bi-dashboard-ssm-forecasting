'use client'

// Phase 38.10 — the Outcome Scenarios slide. Sits immediately after the decision recommendation:
// best / base / worst qualitative outcomes (each with upside, downside and risk drivers) plus the
// cost-of-inaction expansion. Honest — renders the "outcome uncertain" verdict when the model is
// insufficient, never an invented upside.

import { motion } from 'framer-motion'
import { TrendingUp, Minus, TrendingDown, ShieldAlert } from 'lucide-react'
import type { OutcomeScenariosSlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import { SlideAccentBar } from './_chrome'

interface Props {
  schema: OutcomeScenariosSlideSchema
  theme: SlideTheme
  ds: DesignSystem
  slideNumber: number
  totalSlides: number
}

const ICON: Record<string, React.ReactNode> = {
  best: <TrendingUp size={15} />, base: <Minus size={15} />, worst: <TrendingDown size={15} />,
}
const TONE: Record<string, string> = { best: '#16a34a', base: '#ca8a04', worst: '#dc2626' }

export function OutcomeScenariosSlide({ schema, theme: t, ds }: Props) {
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
        {schema.insufficient ? (
          <p style={{ ...ds.type.body, color: t.muted, fontStyle: 'italic' }}>
            Outcome uncertain — insufficient evidence to estimate impact.
          </p>
        ) : (
          <>
            {schema.uncertain && (
              <p className="mb-3 text-[12.5px] italic" style={{ color: t.muted }}>
                Confidence is low — treat these scenarios as directional, not point estimates.
              </p>
            )}
            <div className="grid gap-3 sm:grid-cols-3">
              {schema.cases.map((c, i) => (
                <div key={i} className="rounded-xl border p-3"
                  style={{ borderColor: `${TONE[c.label] ?? t.border}55` }}>
                  <div className="flex items-center gap-1.5 mb-1.5" style={{ color: TONE[c.label] ?? t.accent }}>
                    {ICON[c.label]}
                    <span className="text-[12px] font-bold capitalize tracking-[-0.005em]">{c.label}</span>
                    <span className="ml-auto text-[10px] capitalize" style={{ color: t.muted }}>{c.likelihood}</span>
                  </div>
                  <p className="text-[13px] font-semibold leading-snug" style={{ color: t.foreground }}>{c.narrative}</p>
                  {c.upside && <p className="mt-1.5 text-[11.5px]" style={{ color: t.foreground, opacity: 0.75 }}>↑ {c.upside}</p>}
                  {c.downside && <p className="mt-0.5 text-[11.5px]" style={{ color: t.foreground, opacity: 0.75 }}>↓ {c.downside}</p>}
                </div>
              ))}
            </div>

            {schema.inactionExpansion?.length > 0 && (
              <div className="mt-4 rounded-xl border p-3"
                style={{ borderColor: `${t.muted}33`, background: `${t.muted}0d` }}>
                <div className="flex items-center gap-1.5 mb-1.5" style={{ color: '#dc2626' }}>
                  <ShieldAlert size={14} />
                  <span className="text-[11px] font-semibold tracking-[-0.005em]" style={{ color: t.foreground, opacity: 0.8 }}>
                    If we do nothing
                  </span>
                </div>
                <ul className="space-y-0.5">
                  {schema.inactionExpansion.map((b, i) => (
                    <li key={i} className="text-[12px]" style={{ color: t.foreground, opacity: 0.8 }}>• {b}</li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
