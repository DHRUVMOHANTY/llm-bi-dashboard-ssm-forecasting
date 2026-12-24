import { describe, it, expect } from 'vitest'
import { buildContext, parseIntent } from '../intentParser'
import type { DashboardContext } from '../types'

const ctx: DashboardContext = {
  fields: [
    { field: 'region', label: 'Region', options: ['North', 'South', 'East', 'West'] },
    { field: 'product_category', label: 'Product Category', options: ['Premium', 'Standard', 'Economy'] },
  ],
  ranges: [{ field: 'revenue', label: 'Revenue', min: 0, max: 6000 }],
  measures: ['revenue', 'units_sold'],
  dateField: 'date',
  hasForecast: true,
  currentMode: 'medium',
}

const p = (s: string) => parseIntent(s, ctx)

describe('parseIntent — filtering', () => {
  it('filters a single dimension value', () => {
    const i = p('show north')
    expect(i.action).toBe('filter')
    expect(i.field).toBe('region')
    expect(i.values).toEqual(['North'])
  })

  it('drilldown on "only <value>"', () => {
    const i = p('only premium')
    expect(i.action).toBe('drilldown')
    expect(i.field).toBe('product_category')
    expect(i.values).toEqual(['Premium'])
  })
})

describe('parseIntent — comparison', () => {
  it('compares two values of one dimension', () => {
    const i = p('compare north and south')
    expect(i.action).toBe('compare')
    expect(i.field).toBe('region')
    expect(i.values).toEqual(['North', 'South'])
  })

  it('handles "vs" phrasing', () => {
    const i = p('north vs west revenue')
    expect(i.action).toBe('compare')
    expect(new Set(i.values)).toEqual(new Set(['North', 'West']))
  })
})

describe('parseIntent — numeric range', () => {
  it('parses "over N"', () => {
    const i = p('revenue over 4000')
    expect(i.action).toBe('filter')
    expect(i.range).toEqual({ field: 'revenue', min: 4000 })
  })
  it('parses "between N and M"', () => {
    const i = p('revenue between 1000 and 2000')
    expect(i.range).toEqual({ field: 'revenue', min: 1000, max: 2000 })
  })
  it('parses "below N"', () => {
    const i = p('revenue below 500')
    expect(i.range).toEqual({ field: 'revenue', max: 500 })
  })
})

describe('parseIntent — clear', () => {
  it('resets all', () => {
    const i = p('reset everything')
    expect(i.action).toBe('clear')
    expect(i.field).toBeUndefined()
  })
  it('clears one field when a value is named', () => {
    const i = p('remove north')
    expect(i.action).toBe('clear')
    expect(i.field).toBe('region')
  })
})

describe('parseIntent — cognition + archetype', () => {
  it('switches cognition mode', () => {
    expect(p('switch to detailed').action).toBe('cognition')
    expect(p('switch to detailed').mode).toBe('detailed')
    expect(p('executive snapshot').mode).toBe('minimal')
  })
  it('forces an archetype frame', () => {
    const i = p('tell it as a risk story')
    expect(i.action).toBe('archetype')
    expect(i.archetype).toBe('risk_alert')
  })
  it('does NOT mistake a product named like a mode for a mode switch', () => {
    // "Standard" is a category AND a medium-mode synonym; without a mode verb it stays a filter
    const i = p('show standard')
    expect(i.action).toBe('filter')
    expect(i.field).toBe('product_category')
  })
})

describe('parseIntent — explain', () => {
  it('"why" asks for the archetype explanation', () => {
    const i = p('why')
    expect(i.action).toBe('explain')
    expect(i.explainTarget).toBe('archetype')
  })
  it('"explain the forecast" targets the forecast', () => {
    const i = p('explain the forecast')
    expect(i.action).toBe('explain')
    expect(i.explainTarget).toBe('forecast')
  })
})

describe('parseIntent — focus + unknown', () => {
  it('focuses the forecast', () => {
    const i = p('show the forecast')
    expect(i.action).toBe('focus')
    expect(i.focus).toBe('forecast')
  })
  it('returns unknown for gibberish', () => {
    expect(p('asdfghjkl').action).toBe('unknown')
  })
})

describe('buildContext', () => {
  it('derives fields/ranges/measures from a schema', () => {
    const schema: any = {
      filters: [
        { field: 'date', type: 'date_range' },
        { field: 'revenue', type: 'slider', min: 0, max: 100 },
        { field: 'region', type: 'dropdown', options: ['All', 'North', 'South'] },
        { field: 'city', type: 'multiselect', options: ['All', 'Boston'] },
      ],
      widgets: [{ type: 'forecast', metric: 'revenue' }, { type: 'kpi', metric: 'units_sold' }],
    }
    const c = buildContext(schema, 'minimal')
    expect(c.fields.map((f) => f.field)).toEqual(['region', 'city'])
    expect(c.fields[0].options).toEqual(['North', 'South'])     // 'All' stripped
    expect(c.ranges[0].field).toBe('revenue')
    expect(new Set(c.measures)).toEqual(new Set(['revenue', 'units_sold']))
    expect(c.dateField).toBe('date')
    expect(c.hasForecast).toBe(true)
    expect(c.currentMode).toBe('minimal')
  })
})
