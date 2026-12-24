'use client'

// Phase 37 — the Leadership Decision card. Renders the canonical decision elaborated into a
// recommended action: Why · Expected Impact · Expected Downside · Cost of Inaction · Confidence ·
// Supporting Evidence (37.8), plus the ranked opportunities (37.4). Used at the top of the
// shared DecisionLayerPanel (dashboard / memo / presentation) and on the decision slide.

import React from 'react'
import {
  Gavel, ArrowRight, ShieldAlert, TrendingUp, Link2, GitBranch, Target, Clock,
  ListChecks, User, CalendarClock,
} from 'lucide-react'
import type { LeadershipDecisionSchema } from '@/shared/schema_types/decision'

const CONF_COLOR: Record<string, string> = { High: '#16a34a', Moderate: '#ca8a04', Low: '#6b7280' }
const IMPACT_COLOR: Record<string, string> = { High: '#16a34a', Moderate: '#ca8a04', Low: '#6b7280' }
const URGENCY_COLOR: Record<string, string> = {
  critical: '#dc2626', high: '#ea580c', moderate: '#ca8a04', low: '#6b7280',
}

export function LeadershipDecisionCard({ d }: { d?: LeadershipDecisionSchema | null }) {
  if (!d) return null
  const insufficient = d.sufficient === false

  return (
    <section
      className="w-full rounded-2xl border border-amber-500/30 bg-gradient-to-br from-amber-500/[0.06] to-transparent p-5"
      data-testid="leadership-decision"
    >
      <header className="flex items-center gap-2 mb-3">
        <Gavel size={16} className="text-amber-600" />
        <h2 className="text-sm font-bold uppercase tracking-wide text-foreground/90">Leadership Decision</h2>
        {!insufficient && d.confidenceLabel && (
          <span className="ml-auto text-[11px] font-bold uppercase px-2 py-0.5 rounded-full"
            style={{ color: CONF_COLOR[d.confidenceLabel] ?? '#6b7280',
                     background: `${CONF_COLOR[d.confidenceLabel] ?? '#6b7280'}1a` }}>
            {d.confidenceLabel} confidence{d.confidence != null ? ` · ${Math.round(d.confidence)}/100` : ''}
          </span>
        )}
      </header>

      {/* Recommended action */}
      <p className="text-[17px] font-bold text-foreground leading-snug flex items-start gap-2">
        <ArrowRight size={18} className="mt-0.5 shrink-0 text-amber-600" />
        <span>{d.recommendedAction}</span>
      </p>

      {insufficient ? (
        <p className="mt-2 text-[12.5px] text-muted-foreground italic">{d.why}</p>
      ) : (
        <div className="mt-3 grid gap-x-6 gap-y-2.5 sm:grid-cols-2">
          {d.why && <Field label="Why" value={d.why} />}
          {d.expectedImpact && (
            <Field label="Expected Impact" value={d.expectedImpact}
              chip={d.impact} chipColor={IMPACT_COLOR[d.impact]} />
          )}
          {d.expectedDownside && <Field label="Expected Downside" value={d.expectedDownside} />}
          {d.costOfInaction && (
            <Field label="Cost of Inaction" value={d.costOfInaction}
              icon={<ShieldAlert size={12} className="text-rose-500" />} />
          )}
        </div>
      )}

      {/* Urgency + alternative */}
      {!insufficient && (
        <div className="mt-3 flex flex-wrap items-center gap-3 text-[11px]">
          {d.urgency && (
            <span className="font-bold uppercase px-2 py-0.5 rounded"
              style={{ color: URGENCY_COLOR[d.urgency] ?? '#6b7280',
                       background: `${URGENCY_COLOR[d.urgency] ?? '#6b7280'}1a` }}>
              {d.urgency} urgency
            </span>
          )}
          {d.alternativeAction && (
            <span className="text-muted-foreground">Alternative considered: {d.alternativeAction}</span>
          )}
        </div>
      )}

      {/* Phase 38 — expected outcome + time horizon + best/base/worst */}
      {!insufficient && d.expectedOutcome && (
        <div className="mt-3 rounded-xl border border-emerald-500/25 bg-emerald-500/[0.05] p-3">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 mb-2">
            <span className="flex items-center gap-1.5 text-[12.5px] font-semibold text-foreground/90">
              <Target size={13} className="text-emerald-600" />Expected outcome</span>
            {d.timeHorizon && (
              <span className="flex items-center gap-1 text-[11px] text-muted-foreground">
                <Clock size={11} />{d.timeHorizon}</span>
            )}
          </div>
          <p className="text-[12.5px] text-foreground/85 leading-snug">{d.expectedOutcome}</p>
          {d.outcomeScenarios && (
            <div className="mt-2 grid gap-1.5 sm:grid-cols-3 text-[11.5px]">
              <Scenario label="Best" color="#16a34a" text={d.outcomeScenarios.best} />
              <Scenario label="Base" color="#ca8a04" text={d.outcomeScenarios.base} />
              <Scenario label="Worst" color="#dc2626" text={d.outcomeScenarios.worst} />
            </div>
          )}
        </div>
      )}

      {/* Phase 39 — action plan: next step, owner, review, first actions */}
      {!insufficient && d.actionPlan && (
        <div className="mt-3 rounded-xl border border-sky-500/25 bg-sky-500/[0.05] p-3">
          <div className="flex items-center gap-2 mb-2">
            <ListChecks size={14} className="text-sky-600" />
            <span className="text-[12.5px] font-semibold text-foreground/90">Action plan</span>
            {d.actionPlan.validationFirst && (
              <span className="ml-auto text-[10px] font-bold uppercase px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-600">
                Validate first
              </span>
            )}
          </div>
          <div className="flex flex-wrap gap-x-4 gap-y-1 text-[12px] text-foreground/80">
            <span className="flex items-center gap-1"><ArrowRight size={12} className="text-sky-500" />
              Next: <span className="font-medium">{d.actionPlan.nextStep}</span></span>
            <span className="flex items-center gap-1"><User size={12} className="text-violet-500" />
              {d.actionPlan.owner}</span>
            <span className="flex items-center gap-1"><CalendarClock size={12} className="text-emerald-500" />
              {d.actionPlan.review} review</span>
          </div>
          {d.actionPlan.successMetrics && (d.actionPlan.successMetrics.leading.length > 0
            || d.actionPlan.successMetrics.note) && (
            <p className="mt-2 text-[11px] text-muted-foreground">
              {d.actionPlan.successMetrics.note && !d.actionPlan.successMetrics.leading.length
                ? d.actionPlan.successMetrics.note
                : <>Measured by: {d.actionPlan.successMetrics.leading.join(', ')}
                    {d.actionPlan.successMetrics.lagging.length > 0 &&
                      <> → {d.actionPlan.successMetrics.lagging.join(', ')}</>}</>}
            </p>
          )}
        </div>
      )}

      {/* Phase 37.5 — traceability: evidence count, chain, confidence sources */}
      {!insufficient && (d.evidenceCount != null || d.traceabilityScore != null) && (
        <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-muted-foreground">
          {d.evidenceCount != null && (
            <span className="flex items-center gap-1"><Link2 size={12} className="text-sky-500" />
              {d.evidenceCount} supporting signal{d.evidenceCount === 1 ? '' : 's'}</span>
          )}
          {d.traceabilityScore != null && (
            <span>Traceability {d.traceabilityScore}/100</span>
          )}
        </div>
      )}
      {!insufficient && d.evidenceChain && d.evidenceChain.length > 0 && (
        <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px] text-foreground/70">
          <GitBranch size={12} className="text-violet-500 shrink-0" />
          {d.evidenceChain.map((step, i) => (
            <React.Fragment key={i}>
              <span className="rounded bg-foreground/[0.05] px-1.5 py-0.5">{step}</span>
              {i < d.evidenceChain!.length - 1 && <span className="text-muted-foreground/50">→</span>}
            </React.Fragment>
          ))}
        </div>
      )}
      {!insufficient && d.confidenceTraceability?.available && d.confidenceTraceability.sources && (
        <div className="mt-3 border-t border-border/40 pt-2.5">
          <p className="text-[10.5px] font-bold uppercase tracking-wide text-muted-foreground/70 mb-1.5">
            Confidence Derived From
          </p>
          <div className="flex flex-wrap gap-2">
            {d.confidenceTraceability.sources.map((s, i) => (
              <span key={i} className="text-[11px] rounded-full border border-border/50 px-2 py-0.5 text-foreground/75">
                {s.source}: <span className="tabular-nums font-semibold">{Math.round(s.value)}</span>
              </span>
            ))}
          </div>
        </div>
      )}
      {!insufficient && d.confidenceTraceability && !d.confidenceTraceability.available && (
        <p className="mt-2 text-[11px] italic text-muted-foreground">
          {d.confidenceTraceability.note ?? 'Confidence source unavailable.'}
        </p>
      )}

      {/* v1.2 Task 4 — never a raw percentage alone: level + reasons + how to improve. */}
      {!insufficient && d.confidenceExplanation && (
        <div className="mt-3 border-t border-border/40 pt-2.5">
          <p className="text-[10.5px] font-bold uppercase tracking-wide text-muted-foreground/70 mb-1.5">
            Why This Confidence Level
          </p>
          {d.confidenceExplanation.reasons?.length > 0 && (
            <ul className="space-y-1 mb-2">
              {d.confidenceExplanation.reasons.map((r, i) => (
                <li key={i} className="flex gap-2 text-[12px] text-foreground/80 leading-snug">
                  <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-slate-400" />
                  <span>{r}</span>
                </li>
              ))}
            </ul>
          )}
          {d.confidenceExplanation.howToImprove?.length > 0 && (
            <div className="rounded-lg bg-sky-500/[0.06] border border-sky-500/20 p-2.5">
              <p className="text-[10.5px] font-bold uppercase tracking-wide text-sky-700/80 mb-1">
                How To Improve
              </p>
              <ul className="space-y-1">
                {d.confidenceExplanation.howToImprove.map((h, i) => (
                  <li key={i} className="text-[11.5px] text-foreground/75 leading-snug">{h}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {/* Supporting evidence */}
      {d.supportingEvidence?.filter((e) => e && e.trim()).length > 0 && (
        <div className="mt-3 border-t border-border/40 pt-2.5">
          <p className="text-[10.5px] font-bold uppercase tracking-wide text-muted-foreground/70 mb-1.5">
            Supporting Evidence
          </p>
          <ul className="space-y-1">
            {d.supportingEvidence
              .filter((e) => e && e.trim())
              .map((e, i) => (
                <li key={i} className="flex gap-2 text-[12px] text-foreground/80 leading-snug">
                  <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-amber-500/70" />
                  <span>{e}</span>
                </li>
              ))}
          </ul>
        </div>
      )}

      {/* Ranked opportunities */}
      {d.opportunities?.length > 0 && (
        <div className="mt-3 border-t border-border/40 pt-2.5">
          <p className="text-[10.5px] font-bold uppercase tracking-wide text-muted-foreground/70 mb-1.5">
            Prioritised Opportunities
          </p>
          <div className="space-y-1.5">
            {d.opportunities.map((o, i) => (
              <div key={i} className="flex items-center gap-2 text-[12px]">
                <span className="font-bold text-foreground/80">#{o.ranking}</span>
                <TrendingUp size={12} className="text-emerald-500" />
                <span className="font-semibold text-foreground/90">{o.entity}</span>
                <span className="text-muted-foreground">— {o.reason}</span>
                <span className="ml-auto tabular-nums text-muted-foreground/70">{o.opportunityScore.toFixed(1)}/10</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  )
}

function Scenario({ label, color, text }: { label: string; color: string; text: string }) {
  return (
    <div className="rounded-lg border border-border/40 px-2 py-1.5">
      <span className="text-[10px] font-bold uppercase tracking-wide" style={{ color }}>{label}</span>
      <p className="text-[11px] text-foreground/75 leading-snug mt-0.5">{text}</p>
    </div>
  )
}

function Field({ label, value, chip, chipColor, icon }: {
  label: string; value: string; chip?: string; chipColor?: string; icon?: React.ReactNode
}) {
  return (
    <div>
      <p className="text-[10.5px] font-bold uppercase tracking-wide text-muted-foreground/70 mb-0.5 flex items-center gap-1">
        {icon}{label}
        {chip && (
          <span className="ml-1 font-bold px-1.5 rounded" style={{ color: chipColor ?? '#6b7280',
            background: `${chipColor ?? '#6b7280'}1a` }}>{chip}</span>
        )}
      </p>
      <p className="text-[12.5px] text-foreground/85 leading-snug">{value}</p>
    </div>
  )
}
