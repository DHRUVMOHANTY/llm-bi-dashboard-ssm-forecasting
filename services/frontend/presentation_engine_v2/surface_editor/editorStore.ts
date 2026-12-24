// ── Surface Editor · Override store (with history) ────────────────────────────────
//
// Editing is an OVERRIDE LAYER, never a mutation of the generated deck. The store holds,
// per presentation, a semantic patch set: an ordered list of slide INSTANCES (reorder /
// duplicate / remove) plus bounded per-instance field patches. resolveEffectiveDeck()
// composes (generated + overrides) → effective deck; the visual-intelligence layer
// re-derives on top, so edits can't bypass cognition and are fully reversible.
//
// Undo/redo snapshots the whole `decks` map. Consecutive text edits to the SAME field
// coalesce into one history step (so undo reverts a whole edit, not one keystroke).

import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { SlideSchema } from '@/shared/schema_types/presentation'

/** A slide instance in the effective order. instanceId === sourceId unless duplicated. */
export interface SlideInstance {
  instanceId: string
  sourceId: string
}

/** Bounded, semantic per-slide patch — no raw geometry, no freeform layout. */
export interface SlidePatch {
  layout?: string
  chartType?: 'line' | 'bar' | 'donut' | 'area' | 'stacked_bar' | 'bar_horizontal'
  /** text-field overrides keyed by slide field (title/subtitle/text/label/summary/…) */
  fields?: Record<string, string>
}

export interface DeckEdits {
  /** null until the first structural edit, then the explicit instance order */
  order: SlideInstance[] | null
  patches: Record<string, SlidePatch>
  /** full slide objects for user-inserted slides (sourceId not in the generated deck) */
  added?: Record<string, SlideSchema>
}

type Decks = Record<string, DeckEdits>

interface EditorState {
  editMode: boolean
  setEditMode: (b: boolean) => void
  decks: Decks
  past: Decks[]
  future: Decks[]
  _tag: string | null

  move: (deckId: string, base: SlideInstance[], instanceId: string, dir: -1 | 1) => void
  reorder: (deckId: string, base: SlideInstance[], instanceId: string, toIndex: number) => void
  duplicate: (deckId: string, base: SlideInstance[], instanceId: string) => string | null
  addSlide: (deckId: string, base: SlideInstance[], afterInstanceId: string | null, slide: SlideSchema) => string | null
  remove: (deckId: string, base: SlideInstance[], instanceId: string) => void
  patch: (deckId: string, instanceId: string, p: SlidePatch) => void
  resetSlide: (deckId: string, instanceId: string) => void
  resetDeck: (deckId: string) => void

  undo: () => void
  redo: () => void
  hasEdits: (deckId: string) => boolean
}

const _deck = (decks: Decks, id: string): DeckEdits => decks[id] ?? { order: null, patches: {} }
const HISTORY_CAP = 80

let _seq = 0
const newInstanceId = (sourceId: string) => `${sourceId}__dup${Date.now().toString(36)}${_seq++}`

/** Build the next state with history, coalescing consecutive same-field text edits. */
function commit(s: EditorState, decks: Decks, tag: string): Partial<EditorState> {
  const coalesce = tag.startsWith('patch:') && s._tag === tag
  const past = coalesce ? s.past : [...s.past, s.decks].slice(-HISTORY_CAP)
  return { decks, past, future: [], _tag: tag }
}

export const useEditorStore = create<EditorState>()(
  persist(
    (set, get) => ({
      editMode: false,
      setEditMode: (b) => set({ editMode: b }),
      decks: {},
      past: [],
      future: [],
      _tag: null,

      move: (deckId, base, instanceId, dir) =>
        set((s) => {
          const d = _deck(s.decks, deckId)
          const order = (d.order ?? base).slice()
          const i = order.findIndex((x) => x.instanceId === instanceId)
          const j = i + dir
          if (i < 0 || j < 0 || j >= order.length) return s
          ;[order[i], order[j]] = [order[j], order[i]]
          return commit(s, { ...s.decks, [deckId]: { ...d, order } }, 'struct')
        }),

      reorder: (deckId, base, instanceId, toIndex) =>
        set((s) => {
          const d = _deck(s.decks, deckId)
          const order = (d.order ?? base).slice()
          const from = order.findIndex((x) => x.instanceId === instanceId)
          if (from < 0 || toIndex < 0 || toIndex >= order.length || from === toIndex) return s
          const [item] = order.splice(from, 1)
          order.splice(toIndex, 0, item)
          return commit(s, { ...s.decks, [deckId]: { ...d, order } }, 'struct')
        }),

      duplicate: (deckId, base, instanceId) => {
        let created: string | null = null
        set((s) => {
          const d = _deck(s.decks, deckId)
          const order = (d.order ?? base).slice()
          const i = order.findIndex((x) => x.instanceId === instanceId)
          if (i < 0) return s
          const src = order[i].sourceId
          const inst: SlideInstance = { instanceId: newInstanceId(src), sourceId: src }
          created = inst.instanceId
          order.splice(i + 1, 0, inst)
          const patches = { ...d.patches }
          if (patches[instanceId]) patches[inst.instanceId] = { ...patches[instanceId], fields: { ...patches[instanceId].fields } }
          return commit(s, { ...s.decks, [deckId]: { ...d, order, patches } }, 'struct')
        })
        return created
      },

      addSlide: (deckId, base, afterInstanceId, slide) => {
        let created: string | null = null
        set((s) => {
          const d = _deck(s.decks, deckId)
          const order = (d.order ?? base).slice()
          const at = afterInstanceId ? order.findIndex((x) => x.instanceId === afterInstanceId) : order.length - 1
          const newId = `new${Date.now().toString(36)}${_seq++}`
          created = newId
          order.splice((at < 0 ? order.length - 1 : at) + 1, 0, { instanceId: newId, sourceId: newId })
          const added = { ...(d.added ?? {}), [newId]: { ...slide, id: newId } }
          return commit(s, { ...s.decks, [deckId]: { ...d, order, added } }, 'struct')
        })
        return created
      },

      remove: (deckId, base, instanceId) =>
        set((s) => {
          const d = _deck(s.decks, deckId)
          const order = (d.order ?? base).filter((x) => x.instanceId !== instanceId)
          if (order.length === 0) return s
          const patches = { ...d.patches }
          delete patches[instanceId]
          return commit(s, { ...s.decks, [deckId]: { ...d, order, patches } }, 'struct')
        }),

      patch: (deckId, instanceId, p) =>
        set((s) => {
          const d = _deck(s.decks, deckId)
          const prev = d.patches[instanceId] ?? {}
          const merged: SlidePatch = { ...prev, ...p, fields: { ...(prev.fields ?? {}), ...(p.fields ?? {}) } }
          const field = p.fields ? Object.keys(p.fields)[0] : p.layout !== undefined ? '_layout' : '_chart'
          const tag = p.fields ? `patch:${instanceId}:${field}` : 'struct'
          return commit(s, { ...s.decks, [deckId]: { ...d, patches: { ...d.patches, [instanceId]: merged } } }, tag)
        }),

      resetSlide: (deckId, instanceId) =>
        set((s) => {
          const d = s.decks[deckId]
          if (!d || !d.patches[instanceId]) return s
          const patches = { ...d.patches }
          delete patches[instanceId]
          return commit(s, { ...s.decks, [deckId]: { ...d, patches } }, 'struct')
        }),

      resetDeck: (deckId) =>
        set((s) => {
          if (!s.decks[deckId]) return s
          const decks = { ...s.decks }
          delete decks[deckId]
          return commit(s, decks, 'struct')
        }),

      undo: () =>
        set((s) => {
          if (!s.past.length) return s
          const prev = s.past[s.past.length - 1]
          return { decks: prev, past: s.past.slice(0, -1), future: [s.decks, ...s.future].slice(0, HISTORY_CAP), _tag: null }
        }),

      redo: () =>
        set((s) => {
          if (!s.future.length) return s
          const next = s.future[0]
          return { decks: next, past: [...s.past, s.decks].slice(-HISTORY_CAP), future: s.future.slice(1), _tag: null }
        }),

      hasEdits: (deckId) => {
        const d = get().decks[deckId]
        return Boolean(d && (d.order || Object.keys(d.patches).length > 0))
      },
    }),
    { name: 'aibi-surface-editor', partialize: (s) => ({ decks: s.decks }) },
  ),
)
