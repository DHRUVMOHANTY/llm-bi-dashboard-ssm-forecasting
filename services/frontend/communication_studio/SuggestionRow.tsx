'use client'

// ── Communication Studio · proactive suggestions (dark) ───────────────────────────
import { Lightbulb, Plus } from 'lucide-react'
import type { StudioSuggestion } from '@/shared/utilities/api'

export function SuggestionRow({ suggestions, onApply }: {
  suggestions: StudioSuggestion[]; onApply: (s: StudioSuggestion) => void
}) {
  if (!suggestions?.length) return null
  return (
    <div className="rounded-2xl border border-amber-400/25 bg-amber-400/[0.05] p-3.5">
      <div className="flex items-center gap-1.5 mb-2.5">
        <Lightbulb size={13} className="text-amber-300" />
        <span className="text-[10.5px] font-semibold text-amber-200/80 uppercase tracking-widest">Suggested next steps</span>
      </div>
      <div className="flex flex-col gap-1.5">
        {suggestions.map((s) => (
          <button key={s.id} onClick={() => onApply(s)}
            className="group flex items-start gap-2.5 text-left p-2 rounded-xl border border-transparent hover:border-amber-400/30 hover:bg-amber-400/[0.06] transition-all">
            <span className="w-5 h-5 mt-px rounded-lg bg-amber-400/12 border border-amber-400/25 flex items-center justify-center shrink-0">
              <Plus size={12} className="text-amber-300" />
            </span>
            <span className="min-w-0">
              <span className="block text-[12.5px] font-medium text-foreground/90">{s.label}</span>
              <span className="block text-[11px] text-muted-foreground/80 leading-snug">{s.reason}</span>
            </span>
          </button>
        ))}
      </div>
    </div>
  )
}
