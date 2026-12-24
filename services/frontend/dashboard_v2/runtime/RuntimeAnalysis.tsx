'use client'

import { useState } from 'react'
import { Sparkles, Loader2, Lightbulb, HelpCircle } from 'lucide-react'
import type { RuntimeNarrative } from '@/shared/utilities/api'
import { cn } from '@/shared/utilities/cn'
import { explain, type ExplainTarget, type ExplainCtx } from '@/dashboard_v2/conversation_runtime/explanationEngine'
import type { FilterValue } from '@/dashboard_v2/runtime/interactionStore'

const PRIORITY_STYLE: Record<string, string> = {
  high:   'bg-emerald-500/10 text-emerald-300 border-emerald-500/30',
  medium: 'bg-primary/10 text-primary border-primary/30',
  low:    'bg-muted/30 text-muted-foreground border-border',
}

interface RuntimeAnalysisProps {
  narrative?: RuntimeNarrative
  loading?: boolean
  filters?: Record<string, FilterValue>
  rowCount?: number
  totalRows?: number
}

/**
 * Live Analysis strip — the dashboard's runtime executive read of the filtered view.
 * Reactively reflects the re-derived archetype, summary, and adapted recommendations.
 * Each claim carries a deterministic "why?" explanation. Only shown while active.
 */
export function RuntimeAnalysis({ narrative, loading, filters, rowCount, totalRows }: RuntimeAnalysisProps) {
  if (!narrative && !loading) return null

  const ctx: ExplainCtx = { narrative, filters: filters ?? {}, rowCount, totalRows }

  return (
    <div className="px-4 py-2.5 border-b border-border bg-gradient-to-r from-primary/[0.06] to-transparent">
      <div className="flex items-start gap-2.5">
        <div className="flex items-center gap-1.5 shrink-0 pt-0.5">
          {loading
            ? <Loader2 size={13} className="animate-spin text-primary" />
            : <Sparkles size={13} className="text-primary" />}
          <span className="text-[10px] font-semibold uppercase tracking-wider text-primary/80">
            Live Analysis
          </span>
        </div>

        <div className="min-w-0 flex-1">
          {narrative?.archetypeLabel && (
            <span className="inline-flex items-center mr-2 align-middle">
              <span className="text-[10px] font-medium text-violet-300 bg-violet-500/10 border border-violet-500/25 rounded-full px-2 py-0.5">
                {narrative.archetypeLabel}
              </span>
              <WhyButton target="archetype" ctx={ctx} />
            </span>
          )}
          {narrative?.summary && (
            <span className="text-xs text-foreground/90 leading-relaxed align-middle">
              {narrative.summary}
            </span>
          )}

          {narrative?.recommendations && narrative.recommendations.length > 0 && (
            <div className="flex items-center gap-1.5 flex-wrap mt-1.5">
              <Lightbulb size={11} className="text-muted-foreground shrink-0" />
              {narrative.recommendations.map((r, i) => (
                <span
                  key={i}
                  title={r.description}
                  className={cn(
                    'text-[11px] px-2 py-0.5 rounded-full border cursor-help',
                    PRIORITY_STYLE[r.priority ?? 'medium'] ?? PRIORITY_STYLE.medium,
                  )}
                >
                  {r.title}
                </span>
              ))}
              <WhyButton target="recommendations" ctx={ctx} label="why these?" />
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

// ── "Why?" explanation popover (deterministic, from the explanation engine) ────────

function WhyButton({ target, ctx, label = 'why?' }: { target: ExplainTarget; ctx: ExplainCtx; label?: string }) {
  const [open, setOpen] = useState(false)
  return (
    <span className="relative inline-block align-middle">
      <button
        onClick={(e) => { e.stopPropagation(); setOpen((o) => !o) }}
        className={cn(
          'ml-1.5 inline-flex items-center gap-1 text-[10px] font-medium px-1.5 py-0.5 rounded-full border transition-colors',
          open
            ? 'bg-primary/20 text-primary border-primary/40'
            : 'bg-primary/10 text-primary/90 border-primary/30 hover:bg-primary/20',
        )}
      >
        <HelpCircle size={10} /> {label}
      </button>
      {open && (
        <>
          <div className="fixed inset-0 z-40" onClick={() => setOpen(false)} />
          <div className="absolute left-0 top-full mt-1 z-50 w-72 rounded-lg border border-zinc-700 bg-zinc-900/95 backdrop-blur shadow-xl p-3 text-[11px] leading-relaxed text-zinc-200">
            {explain(target, ctx)}
          </div>
        </>
      )}
    </span>
  )
}
