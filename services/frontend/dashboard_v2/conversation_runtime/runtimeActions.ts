// Intent compiler + executor.
//
// Compiles a ParsedIntent into operations on the EXISTING centralized runtime
// (interactionStore + the same /query recompute path). No parallel execution.

import { useInteractionStore } from '@/dashboard_v2/runtime/interactionStore'
import { useConversationMemory } from './conversationMemory'
import type { FocusTarget, ParsedIntent } from './types'

export interface ExecuteDeps {
  onFocus?: (target: FocusTarget) => void
}

/** Apply a parsed intent to the runtime. Snapshots prior state for undo. */
export function executeIntent(intent: ParsedIntent, deps: ExecuteDeps = {}): void {
  const store = useInteractionStore.getState()
  const before = store.snapshot()
  let mutated = true

  switch (intent.action) {
    case 'filter':
    case 'drilldown': {
      if (intent.range) {
        const { field, min, max } = intent.range
        store.setFilter(field, { min, max }, 'bar')
      } else if (intent.field && intent.values?.length) {
        const v = intent.values.length > 1 ? intent.values : intent.values[0]
        store.setFilter(intent.field, v, 'bar')
      } else {
        mutated = false
      }
      break
    }
    case 'compare': {
      if (intent.field && intent.values && intent.values.length >= 2) {
        store.setFilter(intent.field, intent.values, 'bar')
      } else {
        mutated = false
      }
      break
    }
    case 'clear': {
      if (intent.field) store.removeFilter(intent.field)
      else store.clear()
      break
    }
    case 'cognition': {
      if (intent.mode) store.setCognitionMode(intent.mode)
      else mutated = false
      break
    }
    case 'archetype': {
      if (intent.archetype) store.setArchetypeOverride(intent.archetype)
      else mutated = false
      break
    }
    case 'focus': {
      if (intent.focus) deps.onFocus?.(intent.focus)
      mutated = false   // focus is a view action, not a runtime-state change
      break
    }
    case 'explain':
      mutated = false   // explanation is rendered inline by the palette, no state change
      break
    default:
      mutated = false
  }

  if (mutated) useConversationMemory.getState().push(intent, before)
}

/** Undo the most recent state-changing intent. Returns true if something was undone. */
export function undoLast(): boolean {
  const entry = useConversationMemory.getState().pop()
  if (!entry) return false
  useInteractionStore.getState().restore(entry.before)
  return true
}
