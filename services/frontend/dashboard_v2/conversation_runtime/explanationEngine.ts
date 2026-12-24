// Explanation engine — deterministic "why did this change?" answers, computed from
// the runtime state (filters + narrative + selection scope). No LLM on this path.

import type { RuntimeNarrative } from '@/shared/utilities/api'
import type { FilterValue } from '@/dashboard_v2/runtime/interactionStore'
import type { ExplainTarget } from './types'

export type { ExplainTarget }

export interface ExplainCtx {
  narrative?: RuntimeNarrative
  filters: Record<string, FilterValue>
  rowCount?: number
  totalRows?: number
}

const titleize = (s: string) => s.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())

function scope(ctx: ExplainCtx): string {
  const fields = Object.keys(ctx.filters)
  const sel = fields.length ? `the current selection (${fields.map(titleize).join(', ')})` : 'the full dataset'
  if (typeof ctx.rowCount === 'number' && typeof ctx.totalRows === 'number' && ctx.rowCount < ctx.totalRows) {
    const pct = ctx.totalRows ? Math.round((ctx.rowCount / ctx.totalRows) * 100) : 100
    return `${sel} — ${ctx.rowCount.toLocaleString()} rows (${pct}% of data)`
  }
  return sel
}

export function explain(target: ExplainTarget, ctx: ExplainCtx): string {
  const n = ctx.narrative
  const sparse = typeof ctx.rowCount === 'number' && ctx.rowCount < 30

  if (sparse && target !== 'selection') {
    return `Only ${ctx.rowCount} rows in ${scope(ctx)} — too sparse for a confident read; signals may be noisy.`
  }

  switch (target) {
    case 'archetype': {
      const top = n?.insights?.[0]?.text
      return `Framed as “${n?.archetypeLabel ?? 'Performance Review'}” because the strongest signal across ${scope(ctx)} is ${top ? `“${top}”` : 'the leading metric movement'}.`
    }
    case 'forecast':
      return `The forecast is retrained on ${scope(ctx)} — its projection follows that subset's own history, not the overall dataset.`
    case 'recommendations': {
      const first = n?.recommendations?.[0]?.title
      return `Recommendations target the “${n?.archetypeLabel ?? 'current'}” priorities for ${scope(ctx)}${first ? `, led by “${first}”` : ''}.`
    }
    case 'selection':
      return `You're viewing ${scope(ctx)}.`
  }
}
