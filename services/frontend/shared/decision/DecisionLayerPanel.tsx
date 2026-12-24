'use client'

// Phase 29B.4 — Decision-First Consumption panel.
// Renders the canonical decisionLayer block decision-first: Executive Briefing → Drivers →
// Risks → Recommendations → Forecast Outlook. Used by the dashboard (above the KPI grid), the
// memo (above the metrics table), and the presentation. It renders only what the intelligence
// layer produced — honest empty states, never fabricated content.

import React from 'react'
import {
  Lightbulb, TrendingUp, TrendingDown, AlertTriangle, Target, LineChart, ShieldCheck,
} from 'lucide-react'
import type {
  DecisionLayerSchema, DriverCardSchema, RiskCardSchema, RecommendationCardSchema,
  ForecastOutlookSchema,
} from '@/shared/schema_types/decision'
import { LeadershipDecisionCard } from '@/shared/decision/LeadershipDecisionCard'
import { Surface } from '@/shared/ui'

const URGENCY_COLOR: Record<string, string> = {
  critical: '#dc2626', high: '#ea580c', moderate: '#ca8a04', low: '#6b7280',
}
const SEVERITY_COLOR: Record<string, string> = {
  high: '#dc2626', moderate: '#ea580c', low: '#ca8a04',
}

function pct(v: number | null | undefined): string {
  return v === null || v === undefined ? '—' : `${Math.round(v)}%`
}
function conf(v: number | null | undefined): string {
  return v === null || v === undefined ? '' : `${Math.round(v * 100)}% confidence`
}

export function DecisionLayerPanel({ decision }: { decision?: DecisionLayerSchema | null }) {
  if (!decision) return null
  const { briefing, drivers, risks, recommendations, forecastOutlook, fallback, emptyMessages } = decision

  return (
    <div className="w-full mb-6 space-y-5" data-testid="decision-layer">
      {/* ── Phase 37 Leadership Decision (the recommended action, first) ─ */}
      <LeadershipDecisionCard d={decision.leadershipDecision} />

      {/* ── Executive Briefing — DS V4: one flat Surface, no gradient chrome ── */}
      {/* Guard: the intelligence layer may omit `briefing` entirely (e.g. a below-noise root
          cause with nothing material to brief). Render the section only when it exists —
          honest empty state, never a crash. */}
      {briefing && (
        <Surface className="p-5">
          <header className="flex items-center gap-2 mb-3">
            <Lightbulb size={16} className="text-amber-500" />
            <h2 className="text-[15px] font-semibold text-foreground tracking-[-0.01em]">Executive briefing</h2>
            {(briefing.confidence ?? 0) > 0 && (
              <span className="ml-auto text-[11px] text-muted-foreground">{conf(briefing.confidence)}</span>
            )}
          </header>
          {(briefing.keyTakeaways ?? []).filter((t) => t && t.trim()).length > 0 ? (
            <ul className="space-y-1.5">
              {briefing.keyTakeaways
                .filter((t) => t && t.trim())
                .map((t, i) => (
                  <li key={i} className="flex gap-2 text-[13px] text-foreground/85 leading-relaxed">
                    <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-500/70" />
                    <span>{t}</span>
                  </li>
                ))}
            </ul>
          ) : (
            <p className="text-[13px] text-muted-foreground">{briefing.summary}</p>
          )}
        </Surface>
      )}

      {fallback ? (
        // Whole-business fallback: nothing material to drive, risk, or act on.
        <div className="rounded-xl border border-dashed border-border/60 px-5 py-4 text-[13px] text-muted-foreground">
          <ShieldCheck size={15} className="inline mr-2 -mt-0.5 text-emerald-500/70" />
          {fallback}
        </div>
      ) : (
        <div className="grid gap-5 lg:grid-cols-2">
          {/* Guard every collection: a sparse decision layer may omit drivers/risks/
              recommendations arrays entirely. Fall back to [] so the section shows its honest
              empty message instead of crashing on `.length`. */}
          <DecisionSection title="Why it happened — Drivers" icon={<TrendingUp size={15} className="text-sky-500" />}
            empty={(drivers ?? []).length === 0 ? (emptyMessages?.drivers ?? 'No material drivers identified.') : null}>
            {(drivers ?? []).map((d, i) => <DriverCard key={i} d={d} />)}
          </DecisionSection>

          <DecisionSection title="What could go wrong — Risks" icon={<AlertTriangle size={15} className="text-orange-500" />}
            empty={(risks ?? []).length === 0 ? (emptyMessages?.risks ?? 'No material risks identified.') : null}>
            {(risks ?? []).map((r, i) => <RiskCard key={i} r={r} />)}
          </DecisionSection>

          <DecisionSection title="What to do — Recommendations" icon={<Target size={15} className="text-violet-500" />}
            empty={(recommendations ?? []).length === 0 ? (emptyMessages?.recommendations ?? 'No high-confidence action identified.') : null}>
            {(recommendations ?? []).map((r, i) => <RecommendationCard key={i} r={r} />)}
          </DecisionSection>

          <DecisionSection title="Forecast Outlook" icon={<LineChart size={15} className="text-emerald-500" />}
            empty={forecastOutlook ? null : 'No forecast available.'}>
            {forecastOutlook && <ForecastOutlook o={forecastOutlook} />}
          </DecisionSection>
        </div>
      )}
    </div>
  )
}

function DecisionSection({ title, icon, empty, children }: {
  title: string; icon: React.ReactNode; empty: string | null; children?: React.ReactNode
}) {
  // DS V4: the section is the single Surface; its items are flat divided rows, never nested cards.
  return (
    <Surface className="p-4">
      <header className="flex items-center gap-2 mb-3">
        {icon}
        <h3 className="text-[13.5px] font-semibold text-foreground tracking-[-0.005em]">{title}</h3>
      </header>
      {empty ? (
        <p className="text-[12.5px] text-muted-foreground italic">{empty}</p>
      ) : (
        <div className="divide-y divide-border/40">{children}</div>
      )}
    </Surface>
  )
}

function DriverCard({ d }: { d: DriverCardSchema }) {
  const up = d.direction === 'positive'
  return (
    <div className="py-2.5 first:pt-0 last:pb-0">
      <div className="flex items-center gap-2 mb-1">
        {up ? <TrendingUp size={13} className="text-emerald-500" /> : <TrendingDown size={13} className="text-rose-500" />}
        <span className="text-[12.5px] font-semibold text-foreground/90">{d.title}</span>
        {d.contributionPct !== null && (
          <span className="ml-auto text-[12px] font-bold tabular-nums text-foreground/80">{pct(d.contributionPct)}</span>
        )}
      </div>
      <p className="text-[12px] text-muted-foreground leading-snug">{d.evidence}</p>
      {d.confidence !== null && (
        <p className="mt-1 text-[10.5px] uppercase tracking-wide text-muted-foreground/70">{conf(d.confidence)}</p>
      )}
    </div>
  )
}

function RiskCard({ r }: { r: RiskCardSchema }) {
  return (
    <div className="py-2.5 first:pt-0 last:pb-0">
      <div className="flex items-center gap-2 mb-1">
        <span className="text-[12.5px] font-semibold text-foreground/90">{r.title}</span>
        <span className="ml-auto text-[10px] font-bold uppercase px-1.5 py-0.5 rounded"
          style={{ color: SEVERITY_COLOR[r.severityLabel] ?? '#6b7280', background: `${SEVERITY_COLOR[r.severityLabel] ?? '#6b7280'}1a` }}>
          {r.severityLabel}
        </span>
      </div>
      <p className="text-[12px] text-muted-foreground leading-snug">{r.impact}</p>
      <div className="mt-1 flex items-center gap-3 text-[10.5px] uppercase tracking-wide text-muted-foreground/70">
        {r.timeframe && <span>{r.timeframe}</span>}
        {r.confidence !== null && <span>{conf(r.confidence)}</span>}
      </div>
    </div>
  )
}

function RecommendationCard({ r }: { r: RecommendationCardSchema }) {
  return (
    <div className="py-2.5 first:pt-0 last:pb-0">
      <div className="flex items-center gap-2 mb-1">
        <span className="text-[12.5px] font-semibold text-foreground/90">{r.action}</span>
        <span className="ml-auto text-[10px] font-bold uppercase px-1.5 py-0.5 rounded"
          style={{ color: URGENCY_COLOR[r.urgency] ?? '#6b7280', background: `${URGENCY_COLOR[r.urgency] ?? '#6b7280'}1a` }}>
          {r.urgency}
        </span>
      </div>
      <p className="text-[12px] text-muted-foreground leading-snug">{r.rationale}</p>
      {r.expectedImpact && <p className="mt-1 text-[12px] text-foreground/70 leading-snug">→ {r.expectedImpact}</p>}
      {r.confidence !== null && (
        <p className="mt-1 text-[10.5px] uppercase tracking-wide text-muted-foreground/70">{conf(r.confidence)}</p>
      )}
    </div>
  )
}

function ForecastOutlook({ o }: { o: ForecastOutlookSchema }) {
  return (
    <div className="py-2.5 first:pt-0 last:pb-0">
      <p className="text-[13px] font-semibold text-foreground/90 leading-snug">{o.statement}</p>
      {o.scenarioRange && (
        <p className="mt-1 text-[12px] text-muted-foreground">{o.scenarioRange.text}</p>
      )}
      {o.confidenceLabel && (
        <p className="mt-1 text-[10.5px] uppercase tracking-wide text-muted-foreground/70">{o.confidenceLabel} confidence</p>
      )}
    </div>
  )
}
