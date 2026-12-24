'use client'

import { useState } from 'react'
import { Send, Loader2, Package, MonitorPlay, TrendingUp, Wand2, Star, Search, Target, BarChart3 } from 'lucide-react'
import { cn } from '@/shared/utilities/cn'
import type { StudioSessionState, RecommendationPanelData } from '@/shared/utilities/connectors'

const QUICK = [
  { label: 'Full package', text: 'build the full package', icon: Package,
    hint: 'Generates all three surfaces — dashboard, presentation, and memo — from this same analysis, in one step.' },
  { label: 'Turn into deck', text: 'turn this into a board presentation', icon: MonitorPlay,
    hint: 'Rebuilds what you have now as a paced, narrated presentation deck.' },
  { label: 'Add forecast', text: 'add a forecast', icon: TrendingUp,
    hint: 'Adds a forecast widget for the headline metric to the current surface.' },
  { label: 'Punchier title', text: 'make the title punchier', icon: Wand2,
    hint: 'Rewords the title to be sharper and more executive — the analysis itself doesn\'t change.' },
]

const GRAD = 'hsl(var(--primary))'

export function StudioComposer({ session, sending, onSend, error, recommendations }: {
  session: StudioSessionState; sending: boolean; onSend: (t: string) => void; error: string | null
  recommendations: RecommendationPanelData | null
}) {
  const [text, setText] = useState('')
  const [hoveredQuick, setHoveredQuick] = useState<string | null>(null)
  const hasArtifact = session.artifacts.length > 0

  const submit = () => {
    const t = text.trim()
    if (!t || sending) return
    onSend(t); setText('')
  }
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submit() }
  }
  const chip = (token: string) => setText((p) => (p.trim() ? `${p.trim()} ${token}` : token))

  const vocab = [...new Set([...session.measures, ...session.ratios, ...session.dimensions])].slice(0, 10)
  const reco = recommendations && recommendations.available ? recommendations : null

  return (
    <div className="border-t border-border px-4 py-3 shrink-0">
      {/* quick actions appear once there's something to act on */}
      {hasArtifact && (
        <div className="flex flex-wrap gap-1.5 mb-2.5">
          {QUICK.map((q) => (
            <div key={q.label} className="relative"
              onMouseEnter={() => setHoveredQuick(q.label)}
              onMouseLeave={() => setHoveredQuick((h) => (h === q.label ? null : h))}>
              <button onClick={() => onSend(q.text)} disabled={sending} title={q.hint}
                className="inline-flex items-center gap-1 text-[11px] px-2 py-1 rounded-lg border border-border bg-card/40 text-muted-foreground hover:text-foreground hover:border-primary/40 transition-colors disabled:opacity-50">
                <q.icon size={11} /> {q.label}
              </button>
              {hoveredQuick === q.label && (
                <div className="absolute bottom-full left-0 mb-1.5 w-56 rounded-lg border border-border bg-card px-2.5 py-2 text-[11px] leading-snug text-foreground shadow-lg z-30">
                  {q.hint}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* vocabulary chips — grouped by what the platform already knows about each metric
          (Executive Metric Hierarchy / forecast candidates / drivers / objectives) once the
          recommendation panel has resolved; a flat list before that / if it's unavailable. */}
      {reco ? (
        <div className="flex flex-col gap-1.5 mb-2">
          {reco.recommendedKpis.length > 0 && (
            <ChipGroup icon={Star} items={reco.recommendedKpis.map((k) => k.name)} onClick={chip} />
          )}
          {reco.forecastCandidates.length > 0 && (
            <ChipGroup icon={TrendingUp} items={reco.forecastCandidates.map((f) => f.name)} onClick={chip} />
          )}
          {reco.suggestedDrivers.length > 0 && (
            <ChipGroup icon={Search} items={reco.suggestedDrivers.map((d) => d.name)} onClick={chip} />
          )}
          {reco.businessObjectives.length > 0 && (
            <ChipGroup icon={Target} items={reco.businessObjectives.map((o) => o.name)} onClick={chip} />
          )}
          {reco.supportingMetrics.length > 0 && (
            <ChipGroup icon={BarChart3} items={reco.supportingMetrics.slice(0, 8)} onClick={chip} muted />
          )}
        </div>
      ) : (
        <div className="flex flex-wrap gap-1 mb-2">
          {vocab.map((v) => (
            <button key={v} onClick={() => chip(v)}
              className="text-[10.5px] px-1.5 py-0.5 rounded-md bg-muted/30 text-muted-foreground hover:text-primary hover:bg-primary/10 transition-colors">
              {v}
            </button>
          ))}
        </div>
      )}

      {error && <div className="text-[11px] text-destructive mb-2">{error}</div>}

      <div className="flex items-end gap-2 rounded-xl border border-border bg-background/50 px-3 py-2 focus-within:border-primary/50 transition-colors">
        <textarea
          value={text} onChange={(e) => setText(e.target.value)} onKeyDown={onKey}
          rows={1} disabled={sending}
          placeholder={hasArtifact ? 'Refine, ask, or change surface…' : 'e.g. dashboard on revenue and margin by region'}
          className="flex-1 bg-transparent text-[13px] text-foreground placeholder:text-muted-foreground/40 outline-none resize-none max-h-28 leading-relaxed"
        />
        <button onClick={submit} disabled={!text.trim() || sending}
          className="shrink-0 w-8 h-8 rounded-lg grid place-items-center text-white disabled:opacity-40 transition-opacity"
          style={{ background: GRAD }}>
          {sending ? <Loader2 size={14} className="animate-spin" /> : <Send size={14} />}
        </button>
      </div>
    </div>
  )
}

function ChipGroup({ icon: Icon, items, onClick, muted }: {
  icon: React.ElementType; items: string[]; onClick: (v: string) => void; muted?: boolean
}) {
  if (items.length === 0) return null
  return (
    <div className="flex flex-wrap items-center gap-1">
      <Icon size={10} className="text-muted-foreground/50 shrink-0" />
      {items.map((v) => (
        <button key={v} onClick={() => onClick(v)}
          className={cn('text-[10.5px] px-1.5 py-0.5 rounded-md transition-colors',
            muted ? 'bg-muted/20 text-muted-foreground/70 hover:text-primary hover:bg-primary/10'
                  : 'bg-muted/30 text-muted-foreground hover:text-primary hover:bg-primary/10')}>
          {v}
        </button>
      ))}
    </div>
  )
}
