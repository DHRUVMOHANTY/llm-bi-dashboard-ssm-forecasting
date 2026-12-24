// ── Design System · Cognition + Archetype Modifiers ──────────────────────────────
//
// Visuals are an OUTPUT of cognition. Two inputs reshape the primitive tokens:
//
//   1. Cognition mode  (minimal | medium | detailed) — how much the deck breathes.
//   2. Story archetype (growth_story | risk_alert | …) — the emotional register.
//
// Each modifier is a set of multiplicative SCALES applied on top of the editorial
// baseline. They compose: final = base × density-scale × archetype-scale.

export type CognitionMode = 'minimal' | 'medium' | 'detailed'
export type Mood = 'optimistic' | 'curious' | 'urgent' | 'balanced' | 'calm' | 'neutral'

export interface ScaleSet {
  /** whitespace / padding / gaps */
  space: number
  /** font sizes (functional small text is exempt — see FIXED_SIZE_ROLES) */
  type: number
  /** corner radii — lower = sharper, more analytical */
  radius: number
  /** motion durations — lower = snappier */
  motion: number
}

// ── Cognition-mode scales ─────────────────────────────────────────────────────────
// minimal  → executive snapshot: breathe, enlarge, slow down.
// detailed → strategy deck: tighten, shrink slightly, pack more, quicken.
export const DENSITY_SCALE: Record<CognitionMode, ScaleSet> = {
  minimal:  { space: 1.18, type: 1.06, radius: 1.0,  motion: 1.12 },
  medium:   { space: 1.0,  type: 1.0,  radius: 1.0,  motion: 1.0 },
  detailed: { space: 0.84, type: 0.93, radius: 0.92, motion: 0.92 },
}

// ── Archetype style ─────────────────────────────────────────────────────────────
export interface ArchetypeStyle {
  scale: ScaleSet
  mood: Mood
  /** optional accent nudge (hex) layered over the theme accent; null = theme default */
  accentShift: string | null
}

// growth/opportunity → expansive, bold, optimistic.
// risk → tighter, sharper corners, snappier, urgent.
// turnaround → balanced/neutral. steady → calm, unchanged.
export const ARCHETYPE_STYLE: Record<string, ArchetypeStyle> = {
  growth_story: { scale: { space: 1.05, type: 1.04, radius: 1.0,  motion: 1.0  }, mood: 'optimistic', accentShift: null },
  opportunity:  { scale: { space: 1.04, type: 1.02, radius: 1.0,  motion: 1.0  }, mood: 'curious',    accentShift: null },
  risk_alert:   { scale: { space: 0.9,  type: 0.98, radius: 0.78, motion: 0.85 }, mood: 'urgent',     accentShift: '#ef4444' },
  turnaround:   { scale: { space: 0.97, type: 1.0,  radius: 0.9,  motion: 0.95 }, mood: 'balanced',   accentShift: null },
  steady_state: { scale: { space: 1.0,  type: 1.0,  radius: 1.0,  motion: 1.0  }, mood: 'calm',       accentShift: null },
}

export const NEUTRAL_ARCHETYPE: ArchetypeStyle = {
  scale: { space: 1.0, type: 1.0, radius: 1.0, motion: 1.0 },
  mood: 'neutral',
  accentShift: null,
}

// ── Presentation style modes ────────────────────────────────────────────────────
// A style mode is a communication REGISTER chosen by the user — boardroom vs keynote
// vs consulting. It composes on top of cognition × archetype as another ScaleSet, plus
// a cinematic bias that shifts every slide's visual intensity. Cognition-safe: it only
// scales the same knobs the pipeline already uses; it never restructures slides.

export type StyleMode = 'boardroom' | 'investor' | 'keynote' | 'consulting' | 'operational'

export interface StyleModeDef {
  id: StyleMode
  label: string
  description: string
  scale: ScaleSet
  /** added to every slide's cinematicLevel (clamped 0..1) */
  cinematicBias: number
}

export const STYLE_MODES: Record<StyleMode, StyleModeDef> = {
  boardroom: {
    id: 'boardroom', label: 'Boardroom', description: 'Calm, spacious, executive',
    scale: { space: 1.16, type: 1.08, radius: 1.0, motion: 1.12 }, cinematicBias: 0.12,
  },
  investor: {
    id: 'investor', label: 'Investor', description: 'Bold, confident, optimistic',
    scale: { space: 1.08, type: 1.16, radius: 1.05, motion: 1.05 }, cinematicBias: 0.24,
  },
  keynote: {
    id: 'keynote', label: 'Keynote', description: 'Cinematic, huge type, slow reveals',
    scale: { space: 1.4, type: 1.42, radius: 1.22, motion: 1.32 }, cinematicBias: 0.46,
  },
  consulting: {
    id: 'consulting', label: 'Consulting', description: 'Dense, analytical, sharp',
    scale: { space: 0.8, type: 0.9, radius: 0.68, motion: 0.85 }, cinematicBias: -0.22,
  },
  operational: {
    id: 'operational', label: 'Operational', description: 'Compact, data-heavy review',
    scale: { space: 0.68, type: 0.84, radius: 0.55, motion: 0.76 }, cinematicBias: -0.38,
  },
}

export const STYLE_MODE_LIST: StyleModeDef[] = Object.values(STYLE_MODES)

// Phase 46D — a theme OWNS composition, not just colour. Each deck theme carries a natural
// composition REGISTER, so choosing "Boardroom" vs "Executive Dark" changes the type scale,
// spacing, motion and chrome of every slide — not merely the palette. A user style override
// still wins; this is the default when none is chosen. (Keys are presentation theme ids.)
export const THEME_STYLE_MODE: Record<string, StyleMode> = {
  boardroom_light: 'boardroom',    // calm, spacious, executive — McKinsey/board
  executive_dark: 'keynote',       // cinematic, huge type, slow reveals
  investor_pitch: 'investor',      // bold, confident, optimistic
  canva_creative: 'keynote',       // expressive, cinematic
  luxury_corporate: 'boardroom',   // refined, generous whitespace
  mckinsey_consulting: 'consulting', // dense, analytical, sharp (if a deck uses it)
}

/** The composition register a theme defaults to (Phase 46D). null when the theme has no opinion. */
export function defaultStyleForTheme(themeId: string | null | undefined): StyleMode | null {
  return (themeId && THEME_STYLE_MODE[themeId]) || null
}

const NEUTRAL_STYLE: { scale: ScaleSet; cinematicBias: number } = {
  scale: { space: 1.0, type: 1.0, radius: 1.0, motion: 1.0 },
  cinematicBias: 0,
}

export function getStyleMode(mode: StyleMode | string | null | undefined): { scale: ScaleSet; cinematicBias: number } {
  if (!mode) return NEUTRAL_STYLE
  return STYLE_MODES[mode as StyleMode] ?? NEUTRAL_STYLE
}

export function getDensityScale(mode: CognitionMode | string | undefined): ScaleSet {
  return DENSITY_SCALE[(mode as CognitionMode)] ?? DENSITY_SCALE.medium
}

export function getArchetypeStyle(archetype: string | undefined): ArchetypeStyle {
  if (!archetype) return NEUTRAL_ARCHETYPE
  return ARCHETYPE_STYLE[archetype] ?? NEUTRAL_ARCHETYPE
}

/** Compose two scale sets multiplicatively. */
export function composeScale(a: ScaleSet, b: ScaleSet): ScaleSet {
  return {
    space: a.space * b.space,
    type: a.type * b.type,
    radius: a.radius * b.radius,
    motion: a.motion * b.motion,
  }
}
