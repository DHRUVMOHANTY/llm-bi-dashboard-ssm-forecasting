'use client'

import { Sparkles, Star, TrendingUp, Search, Target, CheckCircle2, Loader2, ArrowRight } from 'lucide-react'
import type { RecommendationPanelData, BusinessObjective } from '@/shared/utilities/connectors'

// AI Studio Smart KPI Recommendation Panel — shown in the canvas the moment a source is
// connected, before any prompt is typed. Every section reads intelligence the platform
// already computed (Executive Metric Hierarchy, ranking, forecast candidates, drivers,
// business objectives); clicking a card/chip sends the same kind of natural-language prompt
// a typed message would, through the existing studio message pipeline — no new generation
// path, no analytics change.
//
// Data is fetched ONCE by the page (see page.tsx) and shared with StudioComposer's grouped
// chips, so opening a fresh session never triggers this moderately expensive intelligence
// build twice.
export function RecommendationPanel({ data, loading, onSend }: {
  data: RecommendationPanelData | null; loading: boolean; onSend: (text: string) => void
}) {
  if (loading) {
    return (
      <div className="flex-1 grid place-items-center bg-background/40">
        <div className="text-center">
          <Loader2 size={20} className="animate-spin text-primary/60 mx-auto mb-2" />
          <p className="text-[12px] text-muted-foreground">Analyzing your data…</p>
        </div>
      </div>
    )
  }

  if (!data || !data.available || data.recommendedKpis.length === 0) {
    return (
      <div className="flex-1 grid place-items-center bg-background/40">
        <div className="text-center px-8">
          <div className="w-12 h-12 rounded-2xl mx-auto mb-3 grid place-items-center bg-card/60 border border-border">
            <Sparkles size={20} className="text-primary" />
          </div>
          <p className="text-[14px] font-medium text-foreground">Your canvas is empty</p>
          <p className="text-[12px] text-muted-foreground mt-1 max-w-xs">
            Describe what you want in the chat and it&apos;ll appear here — live, editable, grounded in your data.
          </p>
        </div>
      </div>
    )
  }

  const { datasetSummary: s, recommendedKpis, forecastCandidates, suggestedDrivers, businessObjectives } = data

  const buildOn = (name: string) => onSend(`Build an executive dashboard focused on ${name}.`)
  const buildOnDriver = (name: string) => onSend(`Build an executive dashboard on ${name}.`)
  const buildOnObjective = (o: BusinessObjective) => {
    const kpi = o.primaryKpis[0]
    const suffix = kpi ? `, focused on ${kpi}` : ''
    onSend(`Build an executive dashboard whose business objective is ${o.name}${suffix}.`)
  }

  return (
    <div className="flex-1 overflow-auto bg-background/40">
      <div className="max-w-[640px] mx-auto px-8 py-10 flex flex-col gap-6">
        {/* header */}
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl grid place-items-center shrink-0"
               style={{ background: 'hsl(var(--primary))' }}>
            <Sparkles size={16} className="text-white" />
          </div>
          <div>
            <div className="text-[14.5px] font-semibold text-foreground">Smart recommendations</div>
            <div className="text-[11.5px] text-muted-foreground">Based on what the platform already found in your data</div>
          </div>
        </div>

        {/* dataset summary */}
        <div className="rounded-xl border border-border bg-card/40 px-4 py-3.5">
          <div className="grid grid-cols-2 gap-y-1.5 gap-x-4">
            {s.domain && <SummaryLine text={`${s.domain} domain detected`} />}
            <SummaryLine text={`${s.metricCount} metrics`} />
            <SummaryLine text={`${s.dimensionCount} dimensions`} />
            {s.timeGrain && <SummaryLine text={`${cap(s.timeGrain)} data detected`} />}
            <SummaryLine text={s.forecastSupported ? 'Forecast supported' : 'Forecast unavailable'}
                         ok={s.forecastSupported} />
          </div>
        </div>

        {/* recommended KPIs */}
        <Section icon={Star} title="Recommended KPIs">
          <div className="flex flex-col gap-2">
            {recommendedKpis.map((k) => (
              <button key={k.name} onClick={() => buildOn(k.name)}
                className="text-left rounded-xl border border-border bg-card/40 hover:border-primary/40 hover:bg-primary/5 transition-colors px-4 py-3 group">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="text-[10.5px] font-semibold text-primary/80 shrink-0">#{k.rank}</span>
                    <span className="text-[13px] font-medium text-foreground truncate">{k.name}</span>
                  </div>
                  <span className="text-[11px] font-semibold text-primary shrink-0">{k.confidence}%</span>
                </div>
                <div className="flex flex-wrap gap-1 mt-1.5">
                  {k.reasons.map((r) => (
                    <span key={r} className="text-[10px] px-1.5 py-0.5 rounded-md bg-muted/40 text-muted-foreground">
                      {r}
                    </span>
                  ))}
                </div>
                <div className="flex items-center gap-1 mt-1.5 text-[10.5px] text-muted-foreground/60 opacity-0 group-hover:opacity-100 transition-opacity">
                  Build a dashboard on this <ArrowRight size={10} />
                </div>
              </button>
            ))}
          </div>
        </Section>

        {/* forecast candidates */}
        {forecastCandidates.length > 0 && (
          <Section icon={TrendingUp} title="Forecast Candidates">
            <ChipRow items={forecastCandidates.map((f) => f.name)} onClick={buildOn} />
          </Section>
        )}

        {/* suggested drivers */}
        {suggestedDrivers.length > 0 && (
          <Section icon={Search} title="Suggested Drivers">
            <ChipRow items={suggestedDrivers.map((d) => d.name)} onClick={buildOnDriver} />
          </Section>
        )}

        {/* business objectives */}
        {businessObjectives.length > 0 && (
          <Section icon={Target} title="Suggested Business Objectives">
            <div className="flex flex-wrap gap-1.5">
              {businessObjectives.map((o) => (
                <button key={o.name} onClick={() => buildOnObjective(o)}
                  className="text-[11.5px] px-2.5 py-1.5 rounded-lg border border-border bg-card/40 text-foreground hover:border-primary/40 hover:bg-primary/5 transition-colors">
                  {o.name}
                </button>
              ))}
            </div>
          </Section>
        )}
      </div>
    </div>
  )
}

function Section({ icon: Icon, title, children }: {
  icon: React.ElementType; title: string; children: React.ReactNode
}) {
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center gap-1.5 text-[11.5px] font-semibold text-foreground">
        <Icon size={13} className="text-primary" /> {title}
      </div>
      {children}
    </div>
  )
}

function ChipRow({ items, onClick }: { items: string[]; onClick: (name: string) => void }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.map((n) => (
        <button key={n} onClick={() => onClick(n)}
          className="text-[11.5px] px-2.5 py-1.5 rounded-lg border border-border bg-card/40 text-foreground hover:border-primary/40 hover:bg-primary/5 transition-colors">
          {n}
        </button>
      ))}
    </div>
  )
}

function SummaryLine({ text, ok = true }: { text: string; ok?: boolean }) {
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
