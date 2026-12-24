// ── Visual Cognition · Per-slide resolver ─────────────────────────────────────────
//
// The backend Visual Intent Layer (visual_intelligence.py) stamps each slide with a
// `visualIntent`. This resolver turns that semantic intent into CONCRETE rendering
// knobs — glow intensity, heading/number scale, accent strength, mood tint, reveal
// pacing — so slides DERIVE their visual treatment from cognition rather than guessing.
//
// Pure + cheap. Resolved once per slide in SlideRenderer (memoized), never per frame.

import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import type {
  VisualIntent, VisualMood, VisualHierarchy, PacingRole,
} from '@/shared/schema_types/presentation'

export interface SlideVisual {
  cinematicLevel: number
  hierarchy: VisualHierarchy
  pacingRole: PacingRole
  mood: VisualMood
  /** ambient background glow alpha (0 when off) */
  glowOpacity: number
  showGlow: boolean
  /** multiply a slide's heading font size */
  headingScale: number
  /** multiply a hero/stat number font size */
  numberScale: number
  /** 0.45–1 — drives accent bar height/opacity */
  accentStrength: number
  /** resolved accent-bar height (px) for this slide */
  accentBarH: number
  /** hex tint expressing the slide's mood */
  moodColor: string
  /** staggered reveal delay (s) for the i-th element, paced by role */
  revealDelay: (i: number) => number
}

// Neutral fallback so pre-Visual-Intent decks still render sensibly.
const DEFAULT_INTENT: VisualIntent = {
  visualWeight: 0.55,
  mood: 'neutral',
  hierarchy: 'primary',
  density: 'standard',
  pacingRole: 'build',
  layoutStyle: 'editorial',
  attentionFlow: 'centered',
  cinematicLevel: 0.5,
}

const ACCENT_BY_HIERARCHY: Record<VisualHierarchy, number> = {
  hero: 1.0, primary: 0.8, supporting: 0.6, ambient: 0.45,
}

function moodColor(mood: VisualMood, t: SlideTheme): string {
  switch (mood) {
    case 'optimistic': return t.success
    case 'urgent':     return t.danger
    case 'cautious':   return t.warning
    default:           return t.accent   // curious | balanced | neutral | calm
  }
}

// Reveal cadence per pacing role: a climax lands deliberately; a build moves briskly.
function revealFactory(role: PacingRole): (i: number) => number {
  const cfg: Record<PacingRole, { base: number; step: number }> = {
    open:     { base: 0.10, step: 0.08 },
    build:    { base: 0.06, step: 0.05 },
    breather: { base: 0.10, step: 0.07 },
    climax:   { base: 0.14, step: 0.10 },
    close:    { base: 0.10, step: 0.07 },
  }
  const { base, step } = cfg[role] ?? cfg.build
  return (i: number) => Math.round((base + i * step) * 100) / 100
}

const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v))

export function resolveSlideVisual(
  intent: VisualIntent | undefined,
  ds: DesignSystem,
  theme: SlideTheme,
): SlideVisual {
  const vi = intent ?? DEFAULT_INTENT
  const accentStrength = ACCENT_BY_HIERARCHY[vi.hierarchy] ?? 0.7
  // Style mode (boardroom/keynote/…) shifts the whole deck's cinematic intensity.
  const cine = clamp(vi.cinematicLevel + (ds.cinematicBias ?? 0), 0, 1)

  return {
    cinematicLevel: cine,
    hierarchy: vi.hierarchy,
    pacingRole: vi.pacingRole,
    mood: vi.mood,
    glowOpacity: clamp(0.06 + cine * 0.36, 0.06, 0.44),
    showGlow: cine >= 0.35,
    headingScale: clamp(0.9 + vi.visualWeight * 0.24, 0.86, 1.18),
    numberScale: clamp(0.85 + cine * 0.3 + vi.visualWeight * 0.08, 0.82, 1.28),
    accentStrength,
    accentBarH: Math.max(2, Math.round(ds.accentBarH * (0.7 + accentStrength * 0.9))),
    moodColor: moodColor(vi.mood, theme),
    revealDelay: revealFactory(vi.pacingRole),
  }
}
