// ── Communication Studio · generation memory ──────────────────────────────────────
// Scoped, deterministic version history (Gamma / Figma / Notion-style). We persist the
// INPUTS of each generation (prompt + controls) plus a plan summary — never the artifact.
// Because generation is deterministic, restoring a version re-runs the same inputs and
// reproduces the exact surface. No autonomous agents, no server state.

import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { StudioControls } from '@/shared/utilities/api'

export interface PlanSummary {
  surface: string
  audience: string
  archetype: string | null
  density: string
  theme: string | null
  focusColumns: string[]
}

export interface GenVersion {
  versionId: string
  createdAt: number
  prompt: string
  controls: StudioControls
  route: string
  summary: PlanSummary
}

interface MemoryState {
  versions: Record<string, GenVersion[]>   // keyed by datasetId, newest first
  /** Record a generation; dedupes against the newest entry with identical inputs.
   *  Returns the versionId that is now current (new or the matched existing one). */
  record: (datasetId: string, v: Omit<GenVersion, 'versionId' | 'createdAt'>) => string
  clear: (datasetId: string) => void
}

const CAP = 24

const sameInputs = (a: GenVersion, p: string, c: StudioControls, surface: string) =>
  a.prompt === p && a.summary.surface === surface && JSON.stringify(a.controls) === JSON.stringify(c)

export const useGenerationMemory = create<MemoryState>()(
  persist(
    (set, get) => ({
      versions: {},
      record: (datasetId, v) => {
        const list = get().versions[datasetId] ?? []
        const top = list[0]
        if (top && sameInputs(top, v.prompt, v.controls, v.summary.surface)) {
          return top.versionId   // identical to the latest — don't spam the timeline
        }
        const versionId = `v-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`
        const entry: GenVersion = { ...v, versionId, createdAt: Date.now() }
        set((s) => ({ versions: { ...s.versions, [datasetId]: [entry, ...list].slice(0, CAP) } }))
        return versionId
      },
      clear: (datasetId) =>
        set((s) => {
          const next = { ...s.versions }
          delete next[datasetId]
          return { versions: next }
        }),
    }),
    { name: 'aibi-studio-memory' },
  ),
)
