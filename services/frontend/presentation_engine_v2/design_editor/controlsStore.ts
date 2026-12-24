// ── Design Editor · Presentation controls store ───────────────────────────────────
//
// Runtime, user-directed visual overrides for presentations. This is the editing
// surface's state — a small, bounded, persisted set of cognition-SAFE knobs. It does
// NOT hold component positions or freeform layout; edits flow through the existing
// visual-cognition → rendering pipeline.
//
// Slice 1: theme override. Structured to grow (style mode, cinematic bias, density)
// in later Phase 18 slices without touching call sites.

import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { PresentationThemeId } from '@/presentation_engine_v2/themes'
import type { StyleMode } from '@/presentation_engine_v2/design_system/modifiers'

interface PresentationControls {
  /** null = use the deck's generated theme; otherwise overrides it live */
  themeOverride: PresentationThemeId | null
  setThemeOverride: (id: PresentationThemeId | null) => void
  /** null = follow cognition; otherwise a chosen communication register */
  styleMode: StyleMode | null
  setStyleMode: (m: StyleMode | null) => void
  /** manual cinematic intensity trim, added on top of the style mode (-0.3..0.3) */
  cinematicBoost: number
  setCinematicBoost: (v: number) => void
  /** editorial chart overlays (peak/trend/focus) on chart + forecast slides */
  storyOverlays: boolean
  setStoryOverlays: (b: boolean) => void
  /** typography identity (heading/body pairing); null = theme default */
  fontPreset: string | null
  setFontPreset: (id: string | null) => void
  /** accent / color grade; null = theme default */
  accentGrade: string | null
  setAccentGrade: (id: string | null) => void
  reset: () => void
}

export const usePresentationControls = create<PresentationControls>()(
  persist(
    (set) => ({
      themeOverride: null,
      setThemeOverride: (id) => set({ themeOverride: id }),
      styleMode: null,
      setStyleMode: (m) => set({ styleMode: m }),
      cinematicBoost: 0,
      setCinematicBoost: (v) => set({ cinematicBoost: v }),
      storyOverlays: true,
      setStoryOverlays: (b) => set({ storyOverlays: b }),
      fontPreset: null,
      setFontPreset: (id) => set({ fontPreset: id }),
      accentGrade: null,
      setAccentGrade: (id) => set({ accentGrade: id }),
      reset: () => set({ themeOverride: null, styleMode: null, cinematicBoost: 0, storyOverlays: true, fontPreset: null, accentGrade: null }),
    }),
    { name: 'aibi-presentation-controls' },
  ),
)
