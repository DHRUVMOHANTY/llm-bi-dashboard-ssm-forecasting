'use client'

// Smart KPI Recommendation Panel — AI Workspace compose screen (Phase 23's "New Analysis").
// Shown the moment a source is selected, BEFORE the user types anything, replacing the
// generic "Start with a business question" template grid with what the platform actually
// found in THIS data: ranked KPIs (Executive Metric Hierarchy), forecast candidates, driver
// candidates, and business objectives. Falls back to the generic grid when unavailable/
// still loading — see WorkspaceCompose in app/studio/page.tsx.
//
// Every card names what it is in plain text next to its icon (not just a symbol) — "Star =
// Recommended KPI", "TrendingUp = Forecast Candidate", "Search = Suggested Driver",
// "Target = Business Objective" — so the meaning never depends on recognizing the glyph.
//
// MULTI-SELECT: cards toggle on/off (any number, across any group) rather than each click
// generating immediately — a click only updates the composed prompt above; the existing
// "Generate" button on the page is the one action that actually builds something, once the
// user is done picking.

import { useState } from 'react'
import { Star, TrendingUp, Search, Target, CheckCircle2, Loader2, Check, X } from 'lucide-react'
import { cn } from '@/shared/utilities/cn'
import type { RecommendationPanelData, BusinessObjective } from '@/shared/utilities/connectors'

type SelKind = 'kpi' | 'forecast' | 'driver' | 'objective'
interface SelItem { kind: SelKind; name: string; clause: string }

function composeSentence(items: SelItem[]): string {
  if (items.length === 0) return ''
  const of = (k: SelKind) => items.filter((i) => i.kind === k)
  const clauses: string[] = []
  const kpis = of('kpi')
  if (kpis.length) clauses.push(`focused on ${kpis.map((i) => i.name).join(', ')}`)
  const objectives = of('objective')
  if (objectives.length) clauses.push(`whose business objective is ${objectives.map((i) => i.name).join(', ')}`)
  const forecasts = of('forecast')
  if (forecasts.length) clauses.push(`with a forecast for ${forecasts.map((i) => i.name).join(', ')}`)
  const drivers = of('driver')
  if (drivers.length) clauses.push(`analyzing ${drivers.map((i) => i.name).join(', ')}`)
  return `Executive dashboard ${clauses.join(', ')}.`
}

export function SmartStartingPoints({ data, loading, onSelectionChange }: {
  data: RecommendationPanelData | null; loading: boolean
  /** Fired with the combined prompt every time a selection changes (possibly ''). Does NOT
      generate anything itself — it fills the page's own prompt box for the existing Generate
      button to use, so picks stay combinable and reviewable before anything is built. */
  onSelectionChange: (prompt: string) => void
}) {
  const [selected, setSelected] = useState<SelItem[]>([])

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-2 py-6 text-[12px] text-muted-foreground">
        <Loader2 size={13} className="animate-spin text-primary/60" /> Analyzing your data for KPI recommendations…
      </div>
    )
  }

  if (!data || !data.available || data.recommendedKpis.length === 0) return null

  const { datasetSummary: s, recommendedKpis, forecastCandidates, suggestedDrivers, businessObjectives } = data

  const isSelected = (kind: SelKind, name: string) => selected.some((i) => i.kind === kind && i.name === name)

  const toggle = (item: SelItem) => {
    const next = isSelected(item.kind, item.name)
      ? selected.filter((i) => !(i.kind === item.kind && i.name === item.name))
      : [...selected, item]
    setSelected(next)
    onSelectionChange(composeSentence(next))
  }

  const clearAll = () => { setSelected([]); onSelectionChange('') }

  return (
    <div className="flex flex-col gap-4">
      {/* dataset summary — every check spells out what it found, in words */}
      <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1.5">
        {s.domain && <SummaryItem text={`${s.domain} domain detected`} />}
        <SummaryItem text={`${s.metricCount} metrics`} />
        <SummaryItem text={`${s.dimensionCount} dimensions`} />
        {s.timeGrain && <SummaryItem text={`${cap(s.timeGrain)} data detected`} />}
        <SummaryItem text={s.forecastSupported ? 'Forecast supported' : 'Forecast unavailable'}
                     ok={s.forecastSupported} />
      </div>

      <div className="text-center text-[11px] text-muted-foreground/70">
        Pick as many as you like — they combine into one prompt below. Press{' '}
        <span className="font-semibold text-foreground/80">Generate</span> when ready.
      </div>

      {selected.length > 0 && (
        <div className="flex items-center justify-center gap-2 text-[11.5px]">
          <span className="text-foreground font-medium">
            {selected.length} selected
          </span>
          <button onClick={clearAll}
            className="inline-flex items-center gap-1 text-muted-foreground hover:text-destructive transition-colors">
            <X size={11} /> Clear
          </button>
        </div>
      )}

      <CardGroup icon={Star} label="Recommended KPIs">
        {recommendedKpis.map((k) => (
          <Card key={k.name} selected={isSelected('kpi', k.name)}
                onClick={() => toggle({ kind: 'kpi', name: k.name, clause: k.name })}
                caption="Recommended KPI" title={k.name}
                meta={`${k.confidence}% confidence`} sub={k.reasons[0]} />
        ))}
      </CardGroup>

      {forecastCandidates.length > 0 && (
        <CardGroup icon={TrendingUp} label="Forecast Candidates">
          {forecastCandidates.map((f) => (
            <Card key={f.name} selected={isSelected('forecast', f.name)}
                  onClick={() => toggle({ kind: 'forecast', name: f.name, clause: f.name })}
                  caption="Forecast Candidate" title={f.name} />
          ))}
        </CardGroup>
      )}

      {suggestedDrivers.length > 0 && (
        <CardGroup icon={Search} label="Suggested Drivers">
          {suggestedDrivers.map((d) => (
            <Card key={d.name} selected={isSelected('driver', d.name)}
                  onClick={() => toggle({ kind: 'driver', name: d.name, clause: d.name })}
                  caption="Suggested Driver" title={d.name} />
          ))}
        </CardGroup>
      )}

      {businessObjectives.length > 0 && (
        <CardGroup icon={Target} label="Business Objectives">
          {businessObjectives.map((o: BusinessObjective) => (
            <Card key={o.name} selected={isSelected('objective', o.name)}
                  onClick={() => toggle({ kind: 'objective', name: o.name, clause: o.name })}
                  caption="Business Objective" title={o.name}
                  sub={o.primaryKpis.length ? `KPIs: ${o.primaryKpis.join(', ')}` : undefined} />
          ))}
        </CardGroup>
      )}
    </div>
  )
}

function CardGroup({ icon: Icon, label, children }: {
  icon: React.ElementType; label: string; children: React.ReactNode
}) {
  return (
    <div>
      <div className="flex items-center gap-1.5 text-[11px] font-semibold text-muted-foreground/70 tracking-[-0.005em] justify-center mb-2">
        <Icon size={12} className="text-primary/80" /> {label}
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
        {children}
      </div>
    </div>
  )
}

function Card({ onClick, selected, caption, title, meta, sub }: {
  onClick: () => void; selected: boolean; caption: string; title: string; meta?: string; sub?: string
}) {
  return (
    <button onClick={onClick} aria-pressed={selected}
      className={cn('group relative text-left rounded-xl border p-3 transition-colors',
        selected
          ? 'border-primary/60 bg-primary/10'
          : 'border-border bg-card/40 hover:border-primary/40 hover:bg-card/80')}>
      {selected && (
        <div className="absolute -top-1.5 -right-1.5 w-4 h-4 rounded-full grid place-items-center text-white"
             style={{ background: 'hsl(var(--primary))' }}>
          <Check size={10} strokeWidth={3} />
        </div>
      )}
      <div className="flex items-center justify-between mb-1.5 gap-2">
        <span className={cn('text-[9.5px] font-semibold uppercase tracking-wide',
          selected ? 'text-primary' : 'text-primary/70')}>{caption}</span>
        {meta && <span className="text-[10px] font-semibold text-primary shrink-0">{meta}</span>}
      </div>
      <div className="text-[12.5px] font-medium text-foreground/90 leading-snug">{title}</div>
      {sub && <div className="text-[10.5px] text-muted-foreground/60 mt-1 leading-snug truncate">{sub}</div>}
    </button>
  )
}

function SummaryItem({ text, ok = true }: { text: string; ok?: boolean }) {
  return (
    <div className="flex items-center gap-1.5 text-[11.5px] text-muted-foreground">
      <CheckCircle2 size={12} className={ok ? 'text-emerald-400' : 'text-muted-foreground/40'} />
      {text}
    </div>
  )
}

function cap(s: string) {
  return s.charAt(0).toUpperCase() + s.slice(1)
}
