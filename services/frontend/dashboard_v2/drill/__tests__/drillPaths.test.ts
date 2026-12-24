import { describe, it, expect } from 'vitest'
import {
  formatDrillPath,
  drillKindLabel,
  drillHintForDimension,
  curateDrillPaths,
} from '../drillPaths'
import type { DrillPathSchema } from '@/shared/schema_types/dashboard'

const paths: DrillPathSchema[] = [
  { name: 'Category ▸ Product', kind: 'entity', levels: ['Category Name', 'Product Name'], confidence: 1.0 },
  { name: 'Customer Geography', kind: 'geographic', levels: ['Customer Country', 'Customer Region', 'Customer City'], confidence: 0.9 },
  { name: 'Order Date Calendar', kind: 'time', levels: ['Year', 'Quarter', 'Month', 'Day'], confidence: 1.0 },
  { name: 'degenerate', kind: 'entity', levels: ['Only One'], confidence: 0.5 },
]

describe('formatDrillPath', () => {
  it('joins levels coarse → fine', () => {
    expect(formatDrillPath(paths[0])).toBe('Category Name ▸ Product Name')
    expect(formatDrillPath(paths[2])).toBe('Year ▸ Quarter ▸ Month ▸ Day')
  })
})

describe('drillKindLabel', () => {
  it('labels each kind', () => {
    expect(drillKindLabel('geographic')).toBe('Geography')
    expect(drillKindLabel('time')).toBe('Time')
    expect(drillKindLabel('entity')).toBe('Hierarchy')
  })
})

describe('drillHintForDimension', () => {
  it('returns the next level down for a non-leaf dimension', () => {
    expect(drillHintForDimension('Category Name', paths)).toEqual({ child: 'Product Name', path: 'Category ▸ Product' })
    expect(drillHintForDimension('Customer Country', paths)?.child).toBe('Customer Region')
    expect(drillHintForDimension('Year', paths)?.child).toBe('Quarter')
  })

  it('returns null for a leaf level or unknown dimension', () => {
    expect(drillHintForDimension('Product Name', paths)).toBeNull()   // leaf
    expect(drillHintForDimension('Discount', paths)).toBeNull()       // not a level
    expect(drillHintForDimension(undefined, paths)).toBeNull()
  })
})

describe('curateDrillPaths', () => {
  it('drops degenerate (<2 level) paths and sorts by confidence', () => {
    const out = curateDrillPaths(paths)
    expect(out.find((p) => p.name === 'degenerate')).toBeUndefined()
    expect(out.length).toBe(3)
    expect(out[0].confidence).toBeGreaterThanOrEqual(out[1].confidence)
  })

  it('handles empty/undefined', () => {
    expect(curateDrillPaths(undefined)).toEqual([])
    expect(curateDrillPaths([])).toEqual([])
  })
})
