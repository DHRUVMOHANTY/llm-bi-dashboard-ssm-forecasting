// Phase 62B — Slide Composer.
//
// Architecture: StoryPlan (backend, Phase 46) → Slide Intent (the schema's own `type` +
// `narrative` contract, Phase 31.2) → Slide Composer (HERE) → Layout Selection (each slide
// component's own split/full/spotlight branch) → Component Population → Presentation.
//
// This layer invents NOTHING. Every field it reads was already computed and attached to the
// slide by the backend (insight_graph.enrich_slides' four-part `narrative` contract, or the
// slide's own `computedData`). Its only job is to decide WHICH already-present fields become a
// visible panel, so a chart/forecast/section slide fills its canvas with real, already-governed
// content instead of one small paragraph and a large blank region — and to collapse gracefully
// (return nothing) when the data isn't there, so no empty card/box is ever rendered.

import type {
  ChartSlideSchema, ForecastSlideSchema, InsightSlideSchema, SlideChartData, SlideNarrativeSchema,
} from '@/shared/schema_types/presentation'

export interface ContributorStat {
  name: string
  value: number
}

export interface SlideComposition {
  /** the slide's own "so what" — Phase 31.2 `narrative.implication`, given a real panel */
  businessImplication?: string
  /** the slide's own next step — Phase 31.2 `narrative.action` */
  recommendation?: string
  /** distribution-only: the largest share, for a donut chart's real headline stat */
  topContributor?: ContributorStat
  /** distribution-only: the smallest share */
  lowestContributor?: ContributorStat
  /** Phase 62C — up to 4 of the slide's own supporting sentences (narrative.evidenceList) */
  evidenceList?: string[]
  /** Phase 62C — the governed confidence behind this slide's matched insight, as a 0-100 pct */
  confidencePct?: number | null
}

/** Phase 62C — the strategic headline insight_graph.enrich_slides already computes for this
 * slide's own metric ("Growth is being purchased through margin sacrifice"), replacing a bare
 * chart/metric title ("Revenue Trend"). Falls back to the schema's own title untouched when no
 * narrative was stamped (byte-identical — no fabricated headline is ever invented here). */
export function resolveHeadline(schema: { title?: string; narrative?: SlideNarrativeSchema }): string {
  return schema.narrative?.headline || schema.title || ''
}

/** Phase 62C — the governed confidence behind this slide's matched insight, as a rounded 0-100
 * percentage for display. null when nothing matched (never render a fabricated confidence). */
export function resolveConfidencePct(schema: { narrative?: SlideNarrativeSchema }): number | null {
  const c = schema.narrative?.confidence
  return c === null || c === undefined ? null : Math.round(c * 100)
}

function contributors(data: SlideChartData | undefined): { top?: ContributorStat; low?: ContributorStat } {
  const items = data?.items
  if (!items || items.length < 2) return {}
  const sorted = [...items].sort((a, b) => b.value - a.value)
  return { top: sorted[0], low: sorted[sorted.length - 1] }
}

function evidenceOf(schema: { narrative?: SlideNarrativeSchema }): string[] | undefined {
  const list = (schema.narrative?.evidenceList ?? []).filter((e) => e && e.trim())
  return list.length > 0 ? list : undefined
}

/** Chart slides: implication/action panel always; contributor stats only for a distribution
 * (donut) chart, since "top/lowest contributor" is only a meaningful frame for a share-of-whole. */
export function resolveChartComposition(schema: ChartSlideSchema): SlideComposition {
  const out: SlideComposition = {}
  if (schema.narrative?.implication) out.businessImplication = schema.narrative.implication
  if (schema.narrative?.action) out.recommendation = schema.narrative.action
  out.evidenceList = evidenceOf(schema)
  out.confidencePct = resolveConfidencePct(schema)
  if (schema.chartType === 'donut') {
    const { top, low } = contributors(schema.computedData)
    if (top) out.topContributor = top
    if (low && low.name !== top?.name) out.lowestContributor = low
  }
  return out
}

export function resolveForecastComposition(schema: ForecastSlideSchema): SlideComposition {
  const out: SlideComposition = {}
  if (schema.narrative?.implication) out.businessImplication = schema.narrative.implication
  if (schema.narrative?.action) out.recommendation = schema.narrative.action
  out.evidenceList = evidenceOf(schema)
  out.confidencePct = resolveConfidencePct(schema)
  return out
}

/** Phase 62C — insight slides carry a cluster of observations, but enrich_slides still stamps
 * ONE slide-level implication/action for the cluster (the same discipline as chart/forecast).
 * Rendered as a shared footer below the observation cards, never fabricated per-card. */
export function resolveInsightComposition(schema: InsightSlideSchema): SlideComposition {
  const out: SlideComposition = {}
  if (schema.narrative?.implication) out.businessImplication = schema.narrative.implication
  if (schema.narrative?.action) out.recommendation = schema.narrative.action
  out.confidencePct = resolveConfidencePct(schema)
  return out
}

export function hasComposition(c: SlideComposition): boolean {
  return Boolean(c.businessImplication || c.recommendation || c.topContributor || c.lowestContributor
    || (c.evidenceList && c.evidenceList.length > 0))
}

/** Presentation-only formatting of an already-computed number — no new arithmetic on facts. */
export function formatContributorValue(n: number): string {
  const abs = Math.abs(n)
  if (abs >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (abs >= 1_000) return `${(n / 1_000).toFixed(1)}K`
  return n.toLocaleString(undefined, { maximumFractionDigits: 1 })
}
