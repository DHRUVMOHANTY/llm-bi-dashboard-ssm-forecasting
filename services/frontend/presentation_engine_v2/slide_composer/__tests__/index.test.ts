import { describe, it, expect } from 'vitest'
import {
  resolveChartComposition, resolveForecastComposition, resolveInsightComposition,
  hasComposition, formatContributorValue, resolveHeadline, resolveConfidencePct,
} from '../index'
import type { ChartSlideSchema, ForecastSlideSchema, InsightSlideSchema } from '@/shared/schema_types/presentation'

function chart(overrides: Partial<ChartSlideSchema> = {}): ChartSlideSchema {
  return {
    id: 'slide_chart_0', type: 'chart', title: 'Revenue Analysis', chartType: 'line',
    computedData: {}, ...overrides,
  }
}

describe('resolveChartComposition', () => {
  it('lifts the slide-own narrative implication/action, invents nothing else', () => {
    const s = chart({ narrative: { headline: 'h', evidence: 'e', implication: 'Margins are compressing.', action: 'Review pricing.' } })
    const c = resolveChartComposition(s)
    expect(c.businessImplication).toBe('Margins are compressing.')
    expect(c.recommendation).toBe('Review pricing.')
    expect(c.topContributor).toBeUndefined()
  })

  it('collapses gracefully when narrative is absent', () => {
    const c = resolveChartComposition(chart())
    expect(hasComposition(c)).toBe(false)
  })

  it('computes top/lowest contributor for a donut chart from already-present items only', () => {
    const s = chart({
      chartType: 'donut',
      computedData: { items: [
        { name: 'West', value: 120 },
        { name: 'East', value: 400 },
        { name: 'North', value: 40 },
      ] },
    })
    const c = resolveChartComposition(s)
    expect(c.topContributor).toEqual({ name: 'East', value: 400 })
    expect(c.lowestContributor).toEqual({ name: 'North', value: 40 })
  })

  it('does not compute contributor stats for a non-distribution chart type', () => {
    const s = chart({ chartType: 'bar', computedData: { items: [{ name: 'A', value: 1 }, { name: 'B', value: 2 }] } })
    const c = resolveChartComposition(s)
    expect(c.topContributor).toBeUndefined()
    expect(c.lowestContributor).toBeUndefined()
  })

  it('omits lowestContributor when it is the same item as topContributor (single-item donut)', () => {
    const s = chart({ chartType: 'donut', computedData: { items: [{ name: 'Only', value: 10 }] } })
    const c = resolveChartComposition(s)
    expect(c.topContributor).toBeUndefined()   // needs >= 2 items to mean anything
    expect(c.lowestContributor).toBeUndefined()
  })
})

describe('resolveForecastComposition', () => {
  it('reuses the same narrative contract as chart slides', () => {
    const s: ForecastSlideSchema = {
      id: 'slide_forecast', type: 'forecast', title: 'Revenue Forecast', metric: 'Revenue',
      narrative: { headline: 'h', evidence: 'e', implication: 'Growth is expected to continue.', action: '' },
    }
    const c = resolveForecastComposition(s)
    expect(c.businessImplication).toBe('Growth is expected to continue.')
    expect(c.recommendation).toBeUndefined()
  })
})

describe('formatContributorValue', () => {
  it('formats without altering the underlying number', () => {
    expect(formatContributorValue(1_250_000)).toBe('1.3M')
    expect(formatContributorValue(4_200)).toBe('4.2K')
    expect(formatContributorValue(37)).toBe('37')
    expect(formatContributorValue(-500)).toBe('-500')
  })
})

// Phase 62C — Executive Narrative Designer

describe('resolveHeadline', () => {
  it('prefers the governed strategic headline over a bare chart title', () => {
    const s = chart({ title: 'Revenue Trend', narrative: { headline: 'Growth is being purchased through margin sacrifice', evidence: '', implication: '', action: '' } })
    expect(resolveHeadline(s)).toBe('Growth is being purchased through margin sacrifice')
  })

  it('falls back to the schema title byte-identically when no narrative was stamped', () => {
    const s = chart({ title: 'Revenue Trend' })
    expect(resolveHeadline(s)).toBe('Revenue Trend')
  })
})

describe('resolveConfidencePct', () => {
  it('converts a 0-1 governed confidence to a rounded percentage', () => {
    const s = chart({ narrative: { headline: 'h', evidence: 'e', implication: '', action: '', confidence: 0.823 } })
    expect(resolveConfidencePct(s)).toBe(82)
  })

  it('returns null rather than fabricating a confidence when none was matched', () => {
    expect(resolveConfidencePct(chart())).toBeNull()
  })
})

describe('resolveChartComposition — evidence + confidence', () => {
  it('carries the evidenceList and confidencePct through untouched', () => {
    const s = chart({
      narrative: {
        headline: 'h', evidence: 'Revenue rose 12%.', implication: 'Momentum is building.', action: '',
        confidence: 0.7, evidenceList: ['Revenue rose 12%.', 'Orders grew in step.'],
      },
    })
    const c = resolveChartComposition(s)
    expect(c.evidenceList).toEqual(['Revenue rose 12%.', 'Orders grew in step.'])
    expect(c.confidencePct).toBe(70)
  })

  it('omits an empty evidenceList rather than rendering an empty panel', () => {
    const s = chart({ narrative: { headline: 'h', evidence: '', implication: '', action: '', evidenceList: [] } })
    expect(resolveChartComposition(s).evidenceList).toBeUndefined()
  })
})

describe('resolveInsightComposition', () => {
  function insight(overrides: Partial<InsightSlideSchema> = {}): InsightSlideSchema {
    return { id: 'slide_insights', type: 'insight', title: 'Key Business Insights', insights: [], ...overrides }
  }

  it('lifts the cluster-level implication/action, never per-card fabrication', () => {
    const s = insight({ narrative: { headline: 'h', evidence: 'e', implication: 'Demand is concentrated in one region.', action: 'Diversify the base.', confidence: 0.65 } })
    const c = resolveInsightComposition(s)
    expect(c.businessImplication).toBe('Demand is concentrated in one region.')
    expect(c.recommendation).toBe('Diversify the base.')
    expect(c.confidencePct).toBe(65)
  })

  it('collapses gracefully when the slide title never matched a governed metric', () => {
    const c = resolveInsightComposition(insight())
    expect(hasComposition(c)).toBe(false)
  })
})
