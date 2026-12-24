import { describe, it, expect, beforeEach } from 'vitest'
import { useInteractionStore, isEmptyValue } from '../interactionStore'

const reset = () => useInteractionStore.setState({ filters: {}, sources: {} })
const state = () => useInteractionStore.getState()

describe('interactionStore', () => {
  beforeEach(reset)

  it('setFilter adds a bar-sourced filter', () => {
    state().setFilter('region', 'North')
    expect(state().filters.region).toBe('North')
    expect(state().sources.region).toBe('bar')
  })

  it('setFilter with an empty value removes the filter', () => {
    state().setFilter('region', 'North')
    state().setFilter('region', 'All')        // 'All' is an empty sentinel
    expect(state().filters.region).toBeUndefined()
    expect(state().sources.region).toBeUndefined()
  })

  it('toggleCrossfilter sets a chart-sourced filter, then clears it on repeat', () => {
    state().toggleCrossfilter('region', 'North')
    expect(state().filters.region).toBe('North')
    expect(state().sources.region).toBe('chart')

    state().toggleCrossfilter('region', 'North')   // same value → toggle off
    expect(state().filters.region).toBeUndefined()
  })

  it('toggleCrossfilter switches to a different value', () => {
    state().toggleCrossfilter('region', 'North')
    state().toggleCrossfilter('region', 'South')
    expect(state().filters.region).toBe('South')
    expect(state().sources.region).toBe('chart')
  })

  it('bar and chart filters coexist under one unified state', () => {
    state().setFilter('city', ['Boston'])          // bar
    state().toggleCrossfilter('region', 'North')   // chart
    expect(state().filters).toEqual({ city: ['Boston'], region: 'North' })
    expect(state().sources).toEqual({ city: 'bar', region: 'chart' })
  })

  it('removeFilter removes one; clear removes all', () => {
    state().setFilter('region', 'North')
    state().setFilter('city', ['Boston'])
    state().removeFilter('region')
    expect(state().filters.region).toBeUndefined()
    expect(state().filters.city).toEqual(['Boston'])

    state().clear()
    expect(Object.keys(state().filters)).toHaveLength(0)
    expect(Object.keys(state().sources)).toHaveLength(0)
  })

  it('empty multiselect / date / slider values do not register', () => {
    state().setFilter('city', [])
    state().setFilter('date', {})
    state().setFilter('rev', { min: undefined, max: undefined })
    expect(Object.keys(state().filters)).toHaveLength(0)
  })
})

describe('isEmptyValue', () => {
  it('treats null / "" / "All" / [] / {} as empty', () => {
    expect(isEmptyValue(null)).toBe(true)
    expect(isEmptyValue('')).toBe(true)
    expect(isEmptyValue('All')).toBe(true)
    expect(isEmptyValue([])).toBe(true)
    expect(isEmptyValue({})).toBe(true)
    expect(isEmptyValue({ start: undefined, end: undefined })).toBe(true)
  })

  it('treats real selections as non-empty', () => {
    expect(isEmptyValue('North')).toBe(false)
    expect(isEmptyValue(['A'])).toBe(false)
    expect(isEmptyValue({ min: 5 })).toBe(false)
    expect(isEmptyValue({ start: '2024-01-01' })).toBe(false)
  })
})
