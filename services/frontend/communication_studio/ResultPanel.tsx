'use client'

// ── Communication Studio · result + refinement loop (dark) ────────────────────────
import {
  Check, ArrowUpRight, RotateCcw, Layers, Minimize2, ShieldAlert, TrendingUp,
  LineChart, LayoutDashboard, MonitorPlay, FileText, Loader2,
} from 'lucide-react'
import type { StudioGenerateResult } from '@/shared/utilities/api'
import { REFINEMENTS, type Refinement, ARCHETYPE_ACCENT } from './constants'

const ICONS = {
  layers: Layers, minimize: Minimize2, shield: ShieldAlert, trending: TrendingUp,
  lineChart: LineChart, dashboard: LayoutDashboard,
  deck: MonitorPlay, memo: FileText,
}

export function ResultPanel({ result, generating, onRefine, onOpen, onReset }: {
  result: StudioGenerateResult; generating: boolean
  onRefine: (r: Refinement) => void; onOpen: () => void; onReset: () => void
}) {
  const { plan, surface } = result
  const surfaceLabel = surface === 'dashboard' ? 'dashboard' : surface === 'memo' ? 'memo' : 'presentation'
  const accent = plan.archetype_override ? ARCHETYPE_ACCENT[plan.archetype_override] : '#818cf8'
  const refinements = REFINEMENTS.filter((r) => !r.surfaces || r.surfaces.includes(surface))

  return (
    <div className="rounded-2xl border border-emerald-500/25 bg-card/60 overflow-hidden">
      <div className="flex items-center gap-3 px-4 py-3 border-b border-border/60" style={{ background: 'linear-gradient(90deg, rgba(16,185,129,0.08), transparent)' }}>
        <span className="w-7 h-7 rounded-full bg-emerald-500/15 border border-emerald-500/40 flex items-center justify-center shrink-0">
          {generating ? <Loader2 size={14} className="animate-spin text-emerald-400" /> : <Check size={14} className="text-emerald-400" />}
        </span>
        <div className="min-w-0 flex-1">
          <div className="text-[13px] font-semibold text-foreground">{generating ? `Refining your ${surfaceLabel}…` : `Your ${surfaceLabel} is ready`}</div>
          <div className="text-[11px] text-muted-foreground truncate">
            {plan.audience} · {(plan.archetype_override ?? 'auto').replace('_', ' ')} · {plan.verbosity}{plan.theme ? ` · ${plan.theme}` : ''}
          </div>
        </div>
        <button onClick={onOpen} disabled={generating}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-[12.5px] font-semibold text-white disabled:opacity-50 transition-all hover:brightness-110 active:scale-[0.98] shrink-0"
          style={{ background: 'linear-gradient(90deg,#10b981,#059669)', boxShadow: '0 6px 18px rgba(16,185,129,0.3)' }}>
          Open {surfaceLabel} <ArrowUpRight size={14} />
        </button>
      </div>
      <div className="p-4">
        <div className="flex items-center justify-between mb-2.5">
          <span className="text-[10.5px] font-semibold text-muted-foreground/60 uppercase tracking-widest">Refine — re-plans &amp; regenerates</span>
          <button onClick={onReset} className="inline-flex items-center gap-1 text-[11px] text-muted-foreground hover:text-foreground"><RotateCcw size={11} /> Start over</button>
        </div>
        <div className="flex flex-wrap gap-2">
          {refinements.map((r) => {
            const Icon = ICONS[r.icon]
            return (
              <button key={r.id} onClick={() => onRefine(r)} disabled={generating}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-[12px] border border-border bg-card/50 text-muted-foreground hover:text-foreground hover:border-primary/40 disabled:opacity-40 disabled:cursor-not-allowed transition-all">
                <Icon size={13} style={{ color: accent }} />{r.label}
              </button>
            )
          })}
        </div>
        {plan.rationale?.length > 0 && (
          <ul className="mt-3 pt-3 border-t border-border/50 space-y-0.5">
            {plan.rationale.slice(0, 4).map((line, i) => (
              <li key={i} className="text-[11px] text-muted-foreground flex items-start gap-1.5"><span className="text-primary/70 mt-px">·</span> {line}</li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
