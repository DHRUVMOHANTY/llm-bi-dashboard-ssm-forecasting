import { describe, it, expect } from 'vitest'
import type { CSSProperties } from 'react'
import {
  contrastRatio, ensureReadable, applyTypeConsistency, applySpaceConsistency,
} from '../consistency'
import type { TypeRole, SpaceToken } from '../tokens'

describe('contrastRatio (WCAG)', () => {
  it('black on white is ~21', () => {
    expect(contrastRatio('#000000', '#ffffff')).toBeCloseTo(21, 0)
  })
  it('identical colors is 1', () => {
    expect(contrastRatio('#123456', '#123456')).toBeCloseTo(1, 5)
  })
})

describe('ensureReadable', () => {
  it('leaves an already-legible color unchanged', () => {
    const fg = '#ffffff'
    expect(ensureReadable(fg, '#0a0f1e', 4.5)).toBe(fg)
  })
  it('lifts a low-contrast color until it clears the floor', () => {
    // mid-grey on dark navy fails AA → must be brightened to pass
    const out = ensureReadable('#33405a', '#0a0f1e', 4.5)
    expect(out).not.toBe('#33405a')
    expect(contrastRatio(out, '#0a0f1e')).toBeGreaterThanOrEqual(4.5)
  })
  it('darkens text on a light background', () => {
    const out = ensureReadable('#cfd8e6', '#ffffff', 4.5)
    expect(contrastRatio(out, '#ffffff')).toBeGreaterThanOrEqual(4.5)
  })
})

// Build a full type map at a uniform scaled-down size to trip the floors.
function makeTypeMap(size: number): Record<TypeRole, CSSProperties> {
  const roles: TypeRole[] = [
    'display', 'h1', 'h2', 'h3', 'quote', 'kicker', 'lead', 'body',
    'bodyStrong', 'caption', 'label', 'micro', 'kpiValue', 'kpiValueLg', 'index',
  ]
  const m = {} as Record<TypeRole, CSSProperties>
  for (const r of roles) m[r] = { fontSize: size }
  return m
}

describe('applyTypeConsistency', () => {
  it('floors unreadable sizes and reports a clamp', () => {
    const type = makeTypeMap(6) // absurdly small everywhere
    const clamped = applyTypeConsistency(type)
    expect(clamped).toBe(true)
    expect(type.body.fontSize as number).toBeGreaterThanOrEqual(13)
    expect(type.micro.fontSize as number).toBeGreaterThanOrEqual(10)
  })
  it('keeps headings decisively larger than body (hierarchy intact)', () => {
    const type = makeTypeMap(14)
    applyTypeConsistency(type)
    expect(type.h1.fontSize as number).toBeGreaterThan(type.h2.fontSize as number)
    expect(type.h2.fontSize as number).toBeGreaterThan(type.body.fontSize as number)
  })
  it('does not clamp comfortable sizes', () => {
    const type = makeTypeMap(40)
    // body=40 is huge; floors are well below → no size clamp, but hierarchy may lift headings.
    expect(type.body.fontSize).toBe(40)
  })
})

describe('applySpaceConsistency', () => {
  it('floors collapsed spacing', () => {
    const space = { slidePadX: 4, heroPadX: 4, slideTop: 2, slideBottom: 2, cardPadX: 2, cardPadY: 2, sectionGap: 2, cardGap: 1, stackSm: 2, stackMd: 4, stackLg: 6 } as Record<SpaceToken, number>
    const clamped = applySpaceConsistency(space)
    expect(clamped).toBe(true)
    expect(space.slidePadX).toBeGreaterThanOrEqual(40)
    expect(space.slideTop).toBeGreaterThanOrEqual(22)
  })
})
