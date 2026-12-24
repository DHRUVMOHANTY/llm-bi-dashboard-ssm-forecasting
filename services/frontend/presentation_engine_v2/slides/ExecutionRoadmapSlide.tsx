'use client'

// Phase 39.11 — the Execution Roadmap slide. Sits after Outcome Scenarios and before Key
// Takeaways: the first-90-days windows, ownership, success metrics and review cadence — so the
// deck closes on exactly what happens next. Honest: renders "No reliable KPI identified" rather
// than inventing a metric.

import { motion } from 'framer-motion'
import { User, Target, CalendarClock } from 'lucide-react'
import type { ExecutionRoadmapSlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import { SlideAccentBar } from './_chrome'

interface Props {
  schema: ExecutionRoadmapSlideSchema
  theme: SlideTheme
  ds: DesignSystem
  slideNumber: number
  totalSlides: number
}

export function ExecutionRoadmapSlide({ schema, theme: t, ds }: Props) {
  const sm = schema.successMetrics
  return (
    <div className="absolute inset-0 flex flex-col" style={{ backgroundColor: 'transparent' }}>
      <SlideAccentBar ds={ds} theme={t} />
      <div style={{ padding: `${ds.space.slideTop}px ${ds.space.slidePadX}px 6px`, flexShrink: 0 }}>
        <motion.h2 initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }} style={{ ...ds.type.h2, color: t.foreground }}>
          {schema.title}
        </motion.h2>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 mt-1.5 text-[11.5px]" style={{ color: t.muted }}>
          <span className="flex items-center gap-1"><User size={12} />{schema.owner} owns it</span>
          {schema.validationFirst && (
            <span className="font-semibold px-1.5 rounded" style={{ color: '#B45309', background: '#B4530915' }}>
              Validate first
            </span>
          )}
        </div>
      </div>

      <div className="flex-1 min-h-0 overflow-auto"
        style={{ padding: `8px ${ds.space.slidePadX}px ${ds.space.slidePadX}px`, color: t.foreground }}>
        {/* First 90 days */}
        <div className="grid gap-3 sm:grid-cols-3">
          {schema.milestones.map((m, i) => (
            <div key={i} className="rounded-xl border p-3" style={{ borderColor: `${t.accent}44` }}>
              <div className="text-[11px] font-semibold tracking-[-0.005em]" style={{ color: t.accent }}>
                {m.window}
              </div>
              <p className="text-[13px] font-semibold mt-0.5" style={{ color: t.foreground }}>{m.focus}</p>
              <ul className="mt-1.5 space-y-0.5">
                {m.actions.slice(0, 3).map((a, j) => (
                  <li key={j} className="text-[11.5px]" style={{ color: t.foreground, opacity: 0.78 }}>• {a}</li>
                ))}
              </ul>
              {m.exitCriteria && (
                <p className="mt-1.5 text-[10.5px] italic" style={{ color: t.muted }}>✓ {m.exitCriteria}</p>
              )}
            </div>
          ))}
        </div>

        <div className="grid gap-4 sm:grid-cols-2 mt-4">
          {/* Success metrics */}
          <div>
            <Header icon={<Target size={14} />} label="Success Metrics" t={t} />
            {sm.leading.length || sm.lagging.length ? (
              <div className="mt-1.5 text-[12px] space-y-1" style={{ color: t.foreground, opacity: 0.85 }}>
                <p><span className="font-semibold">Leading:</span> {sm.leading.join(', ') || '—'}</p>
                <p><span className="font-semibold">Lagging:</span> {sm.lagging.join(', ') || '—'}</p>
                {sm.note && <p className="text-[11px] italic" style={{ color: t.muted }}>{sm.note}</p>}
              </div>
            ) : (
              <p className="mt-1.5 text-[12px] italic" style={{ color: t.muted }}>
                {sm.note || 'No reliable KPI identified.'}
              </p>
            )}
          </div>

          {/* Review cadence */}
          <div>
            <Header icon={<CalendarClock size={14} />} label="Leadership Reviews" t={t} />
            <ul className="mt-1.5 space-y-1">
              {schema.reviewSchedule.map((r, i) => (
                <li key={i} className="text-[12px]" style={{ color: t.foreground, opacity: 0.85 }}>
                  <span className="font-semibold">{r.at}</span> — {r.focus}
                </li>
              ))}
            </ul>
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
