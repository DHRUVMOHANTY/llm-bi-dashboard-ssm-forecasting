// ── Design Editor · Dashboard controls store ──────────────────────────────────────
//
// User-directed visual register for dashboards. Cognition-safe, persisted, bounded —
// it drives density + chart storytelling intensity through the existing renderer.

import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { DashboardVisualMode } from './visualModes'

interface DashboardControls {
  /** null = follow the generated/cognition default */
  visualMode: DashboardVisualMode | null
  setVisualMode: (m: DashboardVisualMode | null) => void
  /** manual density trim on top of the visual mode (0.6 tight .. 1.6 airy) */
  densityBoost: number
  setDensityBoost: (v: number) => void
  /** editorial chart overlays (peak / trend) on dashboard charts */
  storyOverlays: boolean
  setStoryOverlays: (b: boolean) => void
  reset: () => void
}

export const useDashboardControls = create<DashboardControls>()(
  persist(
    (set) => ({
      visualMode: null,
      setVisualMode: (m) => set({ visualMode: m }),
      densityBoost: 1,
      setDensityBoost: (v) => set({ densityBoost: v }),
      storyOverlays: true,
      setStoryOverlays: (b) => set({ storyOverlays: b }),
      reset: () => set({ visualMode: null, densityBoost: 1, storyOverlays: true }),
    }),
    { name: 'aibi-dashboard-controls' },
  ),
)
