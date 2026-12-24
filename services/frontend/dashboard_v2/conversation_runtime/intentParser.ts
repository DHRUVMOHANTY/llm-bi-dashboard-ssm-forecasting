// Deterministic, schema-driven intent parser.
//
// The dashboard schema bounds the vocabulary: filter fields, their option values,
// measures, cognition modes, and archetypes are a finite known set. Parsing is
// therefore entity + verb matching against that set — no freeform NLU, no LLM.

import type { DashboardSchema } from '@/shared/schema_types/dashboard'
import type {
  CognitionMode, DashboardContext, FocusTarget, IntentRange, ParsedIntent,
} from './types'

const norm = (s: string) => s.toLowerCase().replace(/[_\s]+/g, '')
const titleize = (s: string) => s.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())

// ── Context from schema ──────────────────────────────────────────────────────────

export function buildContext(
  schema: DashboardSchema | undefined,
  currentMode: CognitionMode = 'medium',
): DashboardContext {
  const fields: DashboardContext['fields'] = []
  const ranges: DashboardContext['ranges'] = []
  let dateField: string | undefined

  for (const f of schema?.filters ?? []) {
    if (f.type === 'dropdown' || f.type === 'multiselect') {
      fields.push({
        field: f.field,
        label: f.label ?? titleize(f.field),
        options: (f.options ?? []).filter((o) => o !== 'All'),
      })
    } else if (f.type === 'slider') {
      ranges.push({ field: f.field, label: f.label ?? titleize(f.field), min: f.min, max: f.max })
    } else if (f.type === 'date_range') {
      dateField = f.field
    }
  }

  const measures = Array.from(
    new Set(
      (schema?.widgets ?? [])
        .map((w) => (w as { metric?: string }).metric)
        .filter((m): m is string => Boolean(m)),
    ),
  )
  const hasForecast = (schema?.widgets ?? []).some((w) => w.type === 'forecast')

  return { fields, ranges, measures, dateField, hasForecast, currentMode }
}

// ── Vocabulary ────────────────────────────────────────────────────────────────────

const MODE_WORDS: Record<string, CognitionMode> = {
  minimal: 'minimal', snapshot: 'minimal', executive: 'minimal', brief: 'minimal', simple: 'minimal',
  medium: 'medium', standard: 'medium', review: 'medium', balanced: 'medium',
  detailed: 'detailed', deep: 'detailed', strategy: 'detailed', full: 'detailed', analytical: 'detailed',
}

const ARCHETYPE_WORDS: Record<string, string> = {
  growth: 'growth_story', growthstory: 'growth_story',
  risk: 'risk_alert', riskalert: 'risk_alert', warning: 'risk_alert',
  turnaround: 'turnaround', mixed: 'turnaround',
  opportunity: 'opportunity', upside: 'opportunity',
  steady: 'steady_state', stable: 'steady_state', steadystate: 'steady_state',
}

const FOCUS_WORDS: Record<string, FocusTarget> = {
  forecast: 'forecast', predict: 'forecast', prediction: 'forecast', projection: 'forecast', project: 'forecast',
  recommend: 'recommendations', recommendation: 'recommendations', recommendations: 'recommendations', action: 'recommendations',
  insight: 'insights', insights: 'insights',
  kpi: 'kpis', kpis: 'kpis', metric: 'kpis', metrics: 'kpis',
}

const has = (t: string, ...words: string[]) => words.some((w) => t.includes(w))

// ── Parse ───────────────────────────────────────────────────────────────────────

export function parseIntent(raw: string, ctx: DashboardContext): ParsedIntent {
  const text = raw.toLowerCase().trim()
  const ntext = norm(text)
  const base: ParsedIntent = { action: 'unknown', raw, confidence: 0, description: '' }
  if (!text) return base

  // 1) Cognition mode switch
  for (const [word, mode] of Object.entries(MODE_WORDS)) {
    if (has(text, word) && has(text, 'mode', 'switch', 'show', 'make', 'go', 'level', word)) {
      // require an explicit mode-ish verb OR the word being a strong mode token
      if (has(text, 'mode', 'switch', 'level') || ['minimal', 'detailed', 'executive', 'snapshot', 'strategy'].includes(word)) {
        return { ...base, action: 'cognition', mode, confidence: 0.9,
          description: `Switch to ${mode} cognition` }
      }
    }
  }

  // 2) Archetype frame switch ("tell it as a risk story")
  if (has(text, 'as a', 'frame', 'story', 'tell it', 'narrative')) {
    for (const [word, arche] of Object.entries(ARCHETYPE_WORDS)) {
      if (ntext.includes(word)) {
        return { ...base, action: 'archetype', archetype: arche, confidence: 0.85,
          description: `Frame as ${arche.replace('_', ' ')}` }
      }
    }
  }

  // 2.5) Explain ("why did the archetype change?", "explain the forecast")
  if (has(text, 'why', 'explain', 'reason', 'how come')) {
    let t: ParsedIntent['explainTarget'] = 'archetype'
    if (has(text, 'forecast', 'predict', 'projection')) t = 'forecast'
    else if (has(text, 'recommend', 'action')) t = 'recommendations'
    else if (has(text, 'selection', 'filter', 'rows')) t = 'selection'
    return { ...base, action: 'explain', explainTarget: t, confidence: 0.8,
      description: `Explain ${t}` }
  }

  // 3) Entity extraction — option values across all dimension fields
  const matches: { field: string; value: string }[] = []
  for (const f of ctx.fields) {
    for (const opt of f.options) {
      if (ntext.includes(norm(opt))) matches.push({ field: f.field, value: opt })
    }
  }
  const measure = ctx.measures.find((m) => ntext.includes(norm(m)))
  const range = parseRange(text, ctx)

  // 4) Clear / reset
  if (has(text, 'clear', 'reset', 'remove', 'unfilter', 'show all', 'everything')) {
    if (matches.length === 1) {
      return { ...base, action: 'clear', field: matches[0].field, confidence: 0.8,
        description: `Clear ${titleize(matches[0].field)} filter` }
    }
    return { ...base, action: 'clear', confidence: 0.9, description: 'Reset all filters' }
  }

  // 5) Compare ≥2 values of one dimension
  if (has(text, 'compare', ' vs', 'versus', 'against', 'between')) {
    const byField = groupByField(matches)
    const field = pickFieldWithMost(byField)
    if (field && byField[field].length >= 2) {
      return { ...base, action: 'compare', field, values: byField[field], measure, confidence: 0.9,
        description: `Compare ${byField[field].join(' vs ')}` }
    }
  }

  // 6) Numeric range filter
  if (range) {
    return { ...base, action: 'filter', range, measure: range.field, confidence: 0.85,
      description: rangeDescription(range) }
  }

  // 7) Drilldown ("only north", "just premium", "drill into south")
  if (matches.length >= 1 && has(text, 'only', 'just', 'drill', 'focus on', 'isolate')) {
    const m = matches[0]
    return { ...base, action: 'drilldown', field: m.field, values: [m.value], confidence: 0.85,
      description: `Drill into ${m.value}` }
  }

  // 8) Plain filter — one or more matched values
  if (matches.length >= 1) {
    const byField = groupByField(matches)
    const field = pickFieldWithMost(byField)!
    const values = byField[field]
    return { ...base, action: 'filter', field, values, measure, confidence: 0.8,
      description: values.length > 1
        ? `Filter ${titleize(field)} to ${values.join(', ')}`
        : `Filter ${titleize(field)} = ${values[0]}` }
  }

  // 9) Focus a widget group (forecast / recommendations / insights)
  for (const [word, target] of Object.entries(FOCUS_WORDS)) {
    if (text.includes(word)) {
      return { ...base, action: 'focus', focus: target, measure, confidence: 0.6,
        description: `Show ${target}` }
    }
  }

  return { ...base, description: 'Not understood — try a region, metric, or "compare …"' }
}

// ── helpers ───────────────────────────────────────────────────────────────────────

function groupByField(matches: { field: string; value: string }[]): Record<string, string[]> {
  const out: Record<string, string[]> = {}
  for (const m of matches) {
    if (!out[m.field]) out[m.field] = []
    if (!out[m.field].includes(m.value)) out[m.field].push(m.value)
  }
  return out
}

function pickFieldWithMost(byField: Record<string, string[]>): string | undefined {
  let best: string | undefined
  let n = 0
  for (const [field, vals] of Object.entries(byField)) {
    if (vals.length > n) { n = vals.length; best = field }
  }
  return best
}

function parseRange(text: string, ctx: DashboardContext): IntentRange | undefined {
  if (ctx.ranges.length === 0) return undefined
  // pick the range field named in the text, else the only/first one
  const named = ctx.ranges.find((r) => norm(text).includes(norm(r.field)))
  const target = named ?? (ctx.ranges.length === 1 ? ctx.ranges[0] : undefined)
  if (!target) return undefined

  const between = text.match(/between\s+([\d.]+)\s+(?:and|to|-)\s+([\d.]+)/)
  if (between) return { field: target.field, min: Number(between[1]), max: Number(between[2]) }

  const over = text.match(/(?:over|above|more than|greater than|>=?)\s*([\d.]+)/)
  if (over) return { field: target.field, min: Number(over[1]) }

  const under = text.match(/(?:under|below|less than|fewer than|<=?)\s*([\d.]+)/)
  if (under) return { field: target.field, max: Number(under[1]) }

  return undefined
}

function rangeDescription(r: IntentRange): string {
  const f = titleize(r.field)
  if (r.min != null && r.max != null) return `${f} between ${r.min} and ${r.max}`
  if (r.min != null) return `${f} ≥ ${r.min}`
  if (r.max != null) return `${f} ≤ ${r.max}`
  return `${f} range`
}
