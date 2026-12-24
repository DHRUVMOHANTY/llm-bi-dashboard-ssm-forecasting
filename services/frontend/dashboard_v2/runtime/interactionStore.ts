import { create } from 'zustand'

// The unified interaction value shapes. A chart cross-filter click produces a bare
// string (equality); the FilterBar produces strings, arrays, or range objects.
export type FilterValue =
  | string
  | string[]
  | { start?: string; end?: string }
  | { min?: number; max?: number }
  | null

export type FilterSource = 'bar' | 'chart'

export function isEmptyValue(v: FilterValue): boolean {
  if (v == null) return true
  if (Array.isArray(v)) return v.length === 0
  if (typeof v === 'object') {
    const o = v as Record<string, unknown>
    return o.start == null && o.end == null && o.min == null && o.max == null
  }
  return v === '' || v === 'All'
}

/**
 * Centralized interaction intelligence layer.
 *
 * One source of truth for the dashboard's active selection. BOTH the FilterBar and
 * chart cross-filter clicks write here, so there is a single state and a single
 * recompute path — not parallel systems. `sources` records whether each active
 * field came from a control ('bar') or a chart click ('chart'), used for chip styling.
 */
export interface InteractionSnapshot {
  filters: Record<string, FilterValue>
  sources: Record<string, FilterSource>
  cognitionMode: string | null
  archetypeOverride: string | null
}

interface InteractionState extends InteractionSnapshot {
  setFilter: (field: string, value: FilterValue, source?: FilterSource) => void
  toggleCrossfilter: (field: string, value: string) => void
  removeFilter: (field: string) => void
  // Conversational overrides — applied through the same /query recompute path.
  setCognitionMode: (mode: string | null) => void
  setArchetypeOverride: (archetype: string | null) => void
  clear: () => void
  // Undo support for the conversational trail.
  snapshot: () => InteractionSnapshot
  restore: (snap: InteractionSnapshot) => void
}

export const useInteractionStore = create<InteractionState>((set, get) => ({
  filters: {},
  sources: {},
  cognitionMode: null,
  archetypeOverride: null,

  setFilter: (field, value, source = 'bar') =>
    set((s) => {
      const filters = { ...s.filters }
      const sources = { ...s.sources }
      if (isEmptyValue(value)) {
        delete filters[field]
        delete sources[field]
      } else {
        filters[field] = value
        sources[field] = source
      }
      return { filters, sources }
    }),

  // Chart click: select a dimension value, or toggle it off if already active.
  toggleCrossfilter: (field, value) =>
    set((s) => {
      const filters = { ...s.filters }
      const sources = { ...s.sources }
      if (filters[field] === value) {
        delete filters[field]
        delete sources[field]
      } else {
        filters[field] = value
        sources[field] = 'chart'
      }
      return { filters, sources }
    }),

  removeFilter: (field) =>
    set((s) => {
      const filters = { ...s.filters }
      const sources = { ...s.sources }
      delete filters[field]
      delete sources[field]
      return { filters, sources }
    }),

  setCognitionMode: (mode) => set({ cognitionMode: mode }),
  setArchetypeOverride: (archetype) => set({ archetypeOverride: archetype }),

  clear: () => set({ filters: {}, sources: {}, cognitionMode: null, archetypeOverride: null }),

  snapshot: () => {
    const s = get()
    return {
      filters: { ...s.filters },
      sources: { ...s.sources },
      cognitionMode: s.cognitionMode,
      archetypeOverride: s.archetypeOverride,
    }
  },
  restore: (snap) =>
    set({
      filters: { ...snap.filters },
      sources: { ...snap.sources },
      cognitionMode: snap.cognitionMode,
      archetypeOverride: snap.archetypeOverride,
    }),
}))
