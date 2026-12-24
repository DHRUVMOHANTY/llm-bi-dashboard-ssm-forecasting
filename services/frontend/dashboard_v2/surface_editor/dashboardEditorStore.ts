// ── Dashboard Surface Editor · Override store ─────────────────────────────────────
//
// Mirrors the presentation editor: editing is an OVERRIDE LAYER over the generated
// dashboard, never a mutation. Per dashboard we keep removed widget ids, bounded
// per-widget patches (title / chart type), grid layout overrides (from drag/resize),
// and semantically-inserted widgets. resolveEffectiveDashboard() composes
// (generated + overrides) → effective schema; the runtime + visual layers re-derive
// on top. Fully reversible, with undo/redo history + per-widget reset.

import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { ChartType, WidgetSchema } from '@/shared/schema_types/dashboard'

export interface WidgetPatch {
  chartType?: ChartType
  /** text-field overrides (title, subtitle, …) */
  fields?: Record<string, string>
}

export interface GridBox { x: number; y: number; w: number; h: number }

export interface AddedWidget {
  widget: WidgetSchema
  layout: { w: number; h: number; minW?: number; minH?: number }
}

export interface DashEdits {
  removed: string[]
  patches: Record<string, WidgetPatch>
  layouts: Record<string, GridBox>
  /** user-inserted (semantically-detected) widgets, keyed by widget id */
  added?: Record<string, AddedWidget>
}

type DashMap = Record<string, DashEdits>

interface DashEditorState {
  editMode: boolean
  setEditMode: (b: boolean) => void
  selectedId: string | null
  select: (id: string | null) => void
  dashboards: DashMap

  // History (not persisted) — bounded undo/redo over the whole edits map.
  past: DashMap[]
  future: DashMap[]
  /** tag of the last committed action, for coalescing rapid same-target edits */
  lastTag: string | null

  patch: (dashId: string, widgetId: string, p: WidgetPatch) => void
  addWidget: (dashId: string, widget: WidgetSchema, layout: AddedWidget['layout']) => void
  removeWidget: (dashId: string, widgetId: string) => void
  setLayouts: (dashId: string, boxes: Record<string, GridBox>) => void
  resetWidget: (dashId: string, widgetId: string) => void
  resetDash: (dashId: string) => void
  undo: () => void
  redo: () => void
  hasEdits: (dashId: string) => boolean
  hasWidgetEdits: (dashId: string, widgetId: string) => boolean
  canUndo: () => boolean
  canRedo: () => boolean
}

const HISTORY_CAP = 80

const _d = (m: DashMap, id: string): DashEdits => m[id] ?? { removed: [], patches: {}, layouts: {} }

/** Snapshot the current edits map onto the undo stack before a mutation. Consecutive
 *  actions sharing a tag (e.g. typing in one field, dragging one widget) coalesce into
 *  a single undo step. Returns the history slice to merge into the next state. */
function _commit(s: DashEditorState, tag: string | null): Pick<DashEditorState, 'past' | 'future' | 'lastTag'> {
  if (tag && tag === s.lastTag) return { past: s.past, future: [], lastTag: tag }
  return { past: [...s.past, s.dashboards].slice(-HISTORY_CAP), future: [], lastTag: tag }
}

export const useDashboardEditor = create<DashEditorState>()(
  persist(
    (set, get) => ({
      editMode: false,
      setEditMode: (b) => set({ editMode: b, selectedId: b ? get().selectedId : null }),
      selectedId: null,
      select: (id) => set({ selectedId: id }),
      dashboards: {},
      past: [],
      future: [],
      lastTag: null,

      patch: (dashId, widgetId, p) =>
        set((s) => {
          const d = _d(s.dashboards, dashId)
          const prev = d.patches[widgetId] ?? {}
          const merged: WidgetPatch = { ...prev, ...p, fields: { ...(prev.fields ?? {}), ...(p.fields ?? {}) } }
          // Coalesce consecutive edits to the same field (text typing) into one undo step.
          const fieldKey = p.fields ? Object.keys(p.fields).join(',') : 'chartType'
          return {
            ..._commit(s, `patch:${dashId}:${widgetId}:${fieldKey}`),
            dashboards: { ...s.dashboards, [dashId]: { ...d, patches: { ...d.patches, [widgetId]: merged } } },
          }
        }),

      addWidget: (dashId, widget, layout) =>
        set((s) => {
          const d = _d(s.dashboards, dashId)
          return {
            ..._commit(s, null),
            dashboards: { ...s.dashboards, [dashId]: { ...d, added: { ...(d.added ?? {}), [widget.id]: { widget, layout } } } },
            selectedId: widget.id,
          }
        }),

      removeWidget: (dashId, widgetId) =>
        set((s) => {
          const d = _d(s.dashboards, dashId)
          const hist = _commit(s, null)
          // Removing an added widget drops it entirely; a generated one is tombstoned.
          if (d.added?.[widgetId]) {
            const added = { ...d.added }; delete added[widgetId]
            return { ...hist, dashboards: { ...s.dashboards, [dashId]: { ...d, added } }, selectedId: null }
          }
          if (d.removed.includes(widgetId)) return s
          return { ...hist, dashboards: { ...s.dashboards, [dashId]: { ...d, removed: [...d.removed, widgetId] } }, selectedId: null }
        }),

      setLayouts: (dashId, boxes) =>
        set((s) => {
          const d = _d(s.dashboards, dashId)
          // One drag/resize gesture fires many onLayoutChange events → coalesce them.
          return {
            ..._commit(s, `layout:${dashId}`),
            dashboards: { ...s.dashboards, [dashId]: { ...d, layouts: { ...d.layouts, ...boxes } } },
          }
        }),

      resetWidget: (dashId, widgetId) =>
        set((s) => {
          const d = _d(s.dashboards, dashId)
          const patches = { ...d.patches }; delete patches[widgetId]
          const layouts = { ...d.layouts }; delete layouts[widgetId]
          const removed = d.removed.filter((x) => x !== widgetId)
          const added = d.added ? { ...d.added } : undefined
          if (added) delete added[widgetId]
          return {
            ..._commit(s, null),
            dashboards: { ...s.dashboards, [dashId]: { removed, patches, layouts, added } },
          }
        }),

      resetDash: (dashId) =>
        set((s) => {
          const dashboards = { ...s.dashboards }
          delete dashboards[dashId]
          return { ..._commit(s, null), dashboards, selectedId: null }
        }),

      undo: () =>
        set((s) => {
          if (!s.past.length) return s
          const prev = s.past[s.past.length - 1]
          return { dashboards: prev, past: s.past.slice(0, -1), future: [s.dashboards, ...s.future], lastTag: null, selectedId: null }
        }),

      redo: () =>
        set((s) => {
          if (!s.future.length) return s
          const next = s.future[0]
          return { dashboards: next, past: [...s.past, s.dashboards], future: s.future.slice(1), lastTag: null, selectedId: null }
        }),

      hasEdits: (dashId) => {
        const d = get().dashboards[dashId]
        return Boolean(d && (d.removed.length || Object.keys(d.patches).length || Object.keys(d.layouts).length || Object.keys(d.added ?? {}).length))
      },

      hasWidgetEdits: (dashId, widgetId) => {
        const d = get().dashboards[dashId]
        if (!d) return false
        return Boolean(d.patches[widgetId] || d.layouts[widgetId] || d.removed.includes(widgetId) || d.added?.[widgetId])
      },

      canUndo: () => get().past.length > 0,
      canRedo: () => get().future.length > 0,
    }),
    { name: 'aibi-dashboard-editor', partialize: (s) => ({ dashboards: s.dashboards }) },
  ),
)
