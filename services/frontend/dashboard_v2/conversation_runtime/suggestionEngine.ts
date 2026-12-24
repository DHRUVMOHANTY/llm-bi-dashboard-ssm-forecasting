// Suggestion engine — proactive next analytical moves, derived deterministically
// from the live schema + current narrative. These are the dashboard's "what next?".

import type { RuntimeNarrative } from '@/shared/utilities/api'
import type { DashboardContext, ParsedIntent, Suggestion } from './types'

const titleize = (s: string) => s.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())

function intent(partial: Partial<ParsedIntent> & { action: ParsedIntent['action']; description: string }): ParsedIntent {
  return { values: undefined, raw: '', confidence: 1, ...partial } as ParsedIntent
}

export function suggest(
  ctx: DashboardContext,
  narrative: RuntimeNarrative | undefined,
  hasActiveFilters: boolean,
): Suggestion[] {
  const out: Suggestion[] = []

  // Compare the first two options of the highest-cardinality dimension
  const dim = [...ctx.fields].sort((a, b) => b.options.length - a.options.length)[0]
  if (dim && dim.options.length >= 2) {
    const [a, b] = dim.options
    out.push({
      id: 'compare',
      label: `Compare ${a} vs ${b}`,
      hint: titleize(dim.field),
      intent: intent({ action: 'compare', field: dim.field, values: [a, b],
        description: `Compare ${a} vs ${b}` }),
    })
  }

  // Investigate an anomaly/warning surfaced by the current narrative
  const warn = narrative?.insights?.find((i) => i.severity === 'warning' || i.severity === 'negative')
  if (warn?.source) {
    out.push({
      id: 'investigate',
      label: `Investigate ${titleize(warn.source)}`,
      hint: 'anomaly',
      intent: intent({ action: 'focus', focus: 'insights',
        description: `Investigate ${titleize(warn.source)}` }),
    })
  }

  // Drill into the forecast when one exists
  if (ctx.hasForecast) {
    out.push({
      id: 'forecast',
      label: 'Drill into the forecast',
      hint: 'Mamba SSM',
      intent: intent({ action: 'focus', focus: 'forecast', description: 'Show forecast' }),
    })
  }

  // Cognition mode toggle — offer the level you're NOT on
  if (ctx.currentMode !== 'detailed') {
    out.push({
      id: 'detailed',
      label: 'Switch to detailed analysis',
      hint: 'deeper insights',
      intent: intent({ action: 'cognition', mode: 'detailed', description: 'Switch to detailed cognition' }),
    })
  } else {
    out.push({
      id: 'minimal',
      label: 'Switch to executive snapshot',
      hint: 'high level',
      intent: intent({ action: 'cognition', mode: 'minimal', description: 'Switch to minimal cognition' }),
    })
  }

  // Recommendations focus
  if (narrative?.recommendations?.length) {
    out.push({
      id: 'recs',
      label: 'Show recommended actions',
      intent: intent({ action: 'focus', focus: 'recommendations', description: 'Show recommendations' }),
    })
  }

  // Reset when a selection is active
  if (hasActiveFilters) {
    out.push({
      id: 'reset',
      label: 'Reset to full view',
      intent: intent({ action: 'clear', description: 'Reset all filters' }),
    })
  }

  return out
}
