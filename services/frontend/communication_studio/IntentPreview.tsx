'use client'

// ── Communication Studio · "How I read this" (dark) ───────────────────────────────
import { Sparkles, Loader2, ArrowRight } from 'lucide-react'
import type { CommunicationIntent, CommunicationPlan } from '@/shared/utilities/api'
import { ARCHETYPE_ACCENT } from './constants'

function Chip({ children, accent }: { children: React.ReactNode; accent?: string }) {
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] border"
      style={accent ? { borderColor: `${accent}55`, background: `${accent}1a`, color: accent }
        : { borderColor: 'hsl(var(--border))', background: 'hsl(var(--muted)/0.35)', color: 'hsl(var(--foreground))' }}>
      {children}
    </span>
  )
}

export function IntentPreview({ intent, plan, loading }: {
  intent: CommunicationIntent | null; plan: CommunicationPlan | null; loading: boolean
}) {
  if (!intent || !plan) return null
  const accent = intent.archetype ? ARCHETYPE_ACCENT[intent.archetype] : '#818cf8'
  return (
    <div className="rounded-xl border border-border bg-card/40 p-4 space-y-3">
      <div className="flex items-center gap-2">
        <Sparkles size={13} className="text-primary" />
        <span className="text-[11px] font-semibold text-foreground">How I read this</span>
        {loading && <Loader2 size={12} className="animate-spin text-muted-foreground" />}
        <span className="ml-auto text-[10px] text-muted-foreground font-mono">{Math.round(intent.confidence * 100)}% signalled</span>
      </div>
      <div className="flex flex-wrap gap-1.5">
        <Chip>{intent.surface}</Chip>
        <Chip>{intent.audience}</Chip>
        <Chip accent={accent}>{(intent.archetype ?? 'auto archetype').replace('_', ' ')}</Chip>
        <Chip>{intent.density}</Chip>
        <Chip>{intent.tone}</Chip>
        {intent.time_framing && <Chip>{intent.time_framing}</Chip>}
      </div>
      {intent.focus.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[10.5px] text-muted-foreground/70">focus</span>
          {intent.focus.map((f) => <Chip key={f} accent="#60a5fa">{f}</Chip>)}
          {plan.focus_columns.length > 0 && (
            <>
              <ArrowRight size={11} className="text-muted-foreground/50" />
              {plan.focus_columns.map((c) => <Chip key={c} accent="#34d399">{c}</Chip>)}
            </>
          )}
        </div>
      )}
      {plan.rationale.length > 0 && (
        <ul className="space-y-0.5 pt-1 border-t border-border/60">
          {plan.rationale.map((r, i) => (
            <li key={i} className="text-[11px] text-muted-foreground flex items-start gap-1.5"><span className="text-primary/70 mt-px">·</span> {r}</li>
          ))}
        </ul>
      )}
    </div>
  )
}
