// Pure drill-path helpers (Phase 22.5 slice 7) — surface the semantic hierarchies from
// drill intelligence (Phase 22 slice 8) in the UI. No DOM, fully unit-testable.

import type { DrillPathSchema, DrillKind } from '@/shared/schema_types/dashboard'

export const DRILL_SEP = ' ▸ '

/** "Category Name ▸ Product Name" — the readable hierarchy chain. */
export function formatDrillPath(path: DrillPathSchema): string {
  return path.levels.join(DRILL_SEP)
}

/** A short kind label for grouping / tooltips. */
export function drillKindLabel(kind: DrillKind): string {
  return kind === 'geographic' ? 'Geography' : kind === 'time' ? 'Time' : 'Hierarchy'
}

/**
 * If a chart/table dimension is a non-leaf level of a drill path, return the next level
 * down (so the UI can show "drill to <child>"). Returns null when the dimension isn't a
 * drillable level or is already the leaf.
 */
export function drillHintForDimension(
  dimension: string | undefined | null,
  paths: DrillPathSchema[] | undefined,
): { child: string; path: string } | null {
  if (!dimension || !paths) return null
  for (const p of paths) {
    const idx = p.levels.indexOf(dimension)
    if (idx >= 0 && idx < p.levels.length - 1) {
      return { child: p.levels[idx + 1], path: p.name }
    }
  }
  return null
}

/**
 * Curate drill paths for display: real hierarchies (≥2 levels), highest-confidence first,
 * de-duplicated by their level chain, capped. Keeps the bar focused like the filter bar.
 */
export function curateDrillPaths(
  paths: DrillPathSchema[] | undefined,
  cap = 8,
): DrillPathSchema[] {
  if (!paths?.length) return []
  const seen = new Set<string>()
  const out: DrillPathSchema[] = []
  for (const p of [...paths].sort((a, b) => b.confidence - a.confidence)) {
    if (p.levels.length < 2) continue
    const key = p.levels.join('|')
    if (seen.has(key)) continue
    seen.add(key)
    out.push(p)
    if (out.length >= cap) break
  }
  return out
}
