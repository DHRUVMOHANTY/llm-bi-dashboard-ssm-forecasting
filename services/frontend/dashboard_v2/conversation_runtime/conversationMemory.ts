import { create } from 'zustand'
import type { InteractionSnapshot } from '@/dashboard_v2/runtime/interactionStore'
import type { ParsedIntent } from './types'

// The analytical trail: recent intents + the interaction snapshot taken BEFORE each,
// so any step can be undone (restoring the prior runtime state).
export interface HistoryEntry {
  intent: ParsedIntent
  before: InteractionSnapshot
  at: number
}

interface MemoryState {
  history: HistoryEntry[]
  push: (intent: ParsedIntent, before: InteractionSnapshot) => void
  pop: () => HistoryEntry | null
  clear: () => void
}

const MAX = 25

export const useConversationMemory = create<MemoryState>((set, get) => ({
  history: [],
  push: (intent, before) =>
    set((s) => ({ history: [...s.history, { intent, before, at: Date.now() }].slice(-MAX) })),
  pop: () => {
    const h = get().history
    if (h.length === 0) return null
    const last = h[h.length - 1]
    set({ history: h.slice(0, -1) })
    return last
  },
  clear: () => set({ history: [] }),
}))
