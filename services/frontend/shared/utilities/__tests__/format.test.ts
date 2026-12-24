import { describe, it, expect } from 'vitest'
import { formatNumber, formatCurrency } from '../format'

// KPI readability (Phase 22.5 slice 7): large values must come back COMPACT so the card
// renders "$448.4M", never a long string that gets clipped.

describe('formatNumber compact scaling', () => {
  it('scales K / M / B / T', () => {
    expect(formatNumber(15_500_000)).toBe('15.5M')
    expect(formatNumber(448_386_633)).toBe('448.4M')
    expect(formatNumber(2_300_000_000)).toBe('2.3B')
    expect(formatNumber(1_200_000_000_000)).toBe('1.2T')
    expect(formatNumber(7_400)).toBe('7.4K')
  })

  it('keeps small values exact-ish (no suffix)', () => {
    expect(formatNumber(42)).toBe('42.00')
    expect(formatNumber(999)).toBe('999.00')
  })

  it('handles negatives', () => {
    expect(formatNumber(-15_500_000)).toBe('-15.5M')
  })

  it('large values stay short (never clip-length)', () => {
    for (const v of [448_386_633, 2_300_000_000, 1_200_000_000_000]) {
      expect(formatNumber(v).length).toBeLessThanOrEqual(7)
    }
  })
})

describe('formatCurrency', () => {
  it('prefixes the symbol on the compact value', () => {
    expect(formatCurrency(448_386_633)).toBe('$448.4M')
    expect(formatCurrency(1_200_000_000_000)).toBe('$1.2T')
  })
})
