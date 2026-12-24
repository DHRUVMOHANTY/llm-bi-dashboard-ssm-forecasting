// ── Design System · Primitive Tokens ────────────────────────────────────────────
//
// The single source of truth for the presentation engine's visual language.
// These are the EDITORIAL / CINEMATIC base values (Gamma / Beautiful.ai register):
// confident type, generous whitespace, restrained accent, premium depth.
//
// Slides must NOT hard-code font sizes, spacing, radii, or shadows. They consume a
// resolved DesignSystem (see resolve.ts), which scales these primitives by the
// active cognition mode (minimal/medium/detailed) and story archetype.
//
// All numbers are in the native 1280×720 slide-canvas coordinate space.

import type { CSSProperties } from 'react'

// ── Typography roles ──────────────────────────────────────────────────────────────
// Each role is a partial CSSProperties block (font family is injected by the resolver
// from the active theme). Sizes here are the MEDIUM-mode / neutral-archetype baseline.

export type TypeRole =
  | 'display'      // the climax stat — one giant number
  | 'h1'           // hero title
  | 'h2'           // slide title
  | 'h3'           // sub-section heading
  | 'quote'        // pull-quote / narrative blockquote
  | 'kicker'       // uppercase eyebrow above a headline
  | 'lead'         // opening paragraph / subtitle
  | 'body'         // standard paragraph
  | 'bodyStrong'   // emphasised body
  | 'caption'      // secondary supporting text
  | 'label'        // small uppercase tag/label
  | 'micro'        // footer / page number
  | 'kpiValue'     // KPI card value
  | 'kpiValueLg'   // hero (spotlight) KPI value
  | 'index'        // large ordinal numerals ("01")

type RoleSpec = CSSProperties & { __family: 'heading' | 'body' }

// fontSize / fontWeight / lineHeight / letterSpacing + which font family to use.
export const TYPE_RAMP: Record<TypeRole, RoleSpec> = {
  display:    { __family: 'heading', fontSize: 128, fontWeight: 800, lineHeight: 0.92, letterSpacing: '-0.035em' },
  h1:         { __family: 'heading', fontSize: 64,  fontWeight: 700, lineHeight: 1.05, letterSpacing: '-0.025em' },
  h2:         { __family: 'heading', fontSize: 34,  fontWeight: 700, lineHeight: 1.15, letterSpacing: '-0.015em' },
  h3:         { __family: 'heading', fontSize: 22,  fontWeight: 700, lineHeight: 1.25, letterSpacing: '-0.01em' },
  quote:      { __family: 'heading', fontSize: 24,  fontWeight: 600, lineHeight: 1.5,  letterSpacing: '-0.01em' },
  kicker:     { __family: 'body',    fontSize: 13,  fontWeight: 700, lineHeight: 1,    letterSpacing: '0.18em', textTransform: 'uppercase' },
  lead:       { __family: 'body',    fontSize: 20,  fontWeight: 400, lineHeight: 1.6,  letterSpacing: '0' },
  body:       { __family: 'body',    fontSize: 16,  fontWeight: 400, lineHeight: 1.7,  letterSpacing: '0' },
  bodyStrong: { __family: 'body',    fontSize: 16,  fontWeight: 600, lineHeight: 1.6,  letterSpacing: '0' },
  caption:    { __family: 'body',    fontSize: 13,  fontWeight: 500, lineHeight: 1.5,  letterSpacing: '0.01em' },
  label:      { __family: 'body',    fontSize: 11,  fontWeight: 700, lineHeight: 1,    letterSpacing: '0.12em', textTransform: 'uppercase' },
  micro:      { __family: 'body',    fontSize: 11,  fontWeight: 500, lineHeight: 1,    letterSpacing: '0.02em' },
  kpiValue:   { __family: 'heading', fontSize: 40,  fontWeight: 700, lineHeight: 1,    letterSpacing: '-0.02em' },
  kpiValueLg: { __family: 'heading', fontSize: 68,  fontWeight: 800, lineHeight: 0.98, letterSpacing: '-0.03em' },
  index:      { __family: 'heading', fontSize: 28,  fontWeight: 800, lineHeight: 1,    letterSpacing: '-0.01em' },
}

// Roles whose font SIZE should NOT scale with cognition/archetype type-scale
// (small functional UI text that must stay legible and stable).
export const FIXED_SIZE_ROLES: ReadonlySet<TypeRole> = new Set(['micro', 'label', 'caption'])

// ── Spacing scale ───────────────────────────────────────────────────────────────
// Semantic spacing tokens (px @ native canvas). Scaled by the resolver's space-scale.

export type SpaceToken =
  | 'slidePadX' | 'heroPadX' | 'slideTop' | 'slideBottom'
  | 'headerGap' | 'sectionGap' | 'cardGap'
  | 'cardPadX' | 'cardPadY'
  | 'stackSm' | 'stackMd' | 'stackLg'

export const SPACE: Record<SpaceToken, number> = {
  slidePadX:   64,
  heroPadX:    96,
  slideTop:    36,
  slideBottom: 36,
  headerGap:   14,
  sectionGap:  28,
  cardGap:     16,
  cardPadX:    24,
  cardPadY:    22,
  stackSm:     10,
  stackMd:     16,
  stackLg:     24,
}

// Structural constants that do NOT scale (chrome that must stay pixel-stable).
export const ACCENT_BAR_H = 3
export const FOOTER_H = 40

// ── Radius scale ────────────────────────────────────────────────────────────────
export type RadiusToken = 'sm' | 'md' | 'lg' | 'xl' | 'pill'

export const RADIUS: Record<RadiusToken, number> = {
  sm: 8,
  md: 12,
  lg: 16,
  xl: 24,
  pill: 999,
}

// ── Elevation / shadow ──────────────────────────────────────────────────────────
// Resolved per theme (dark themes carry heavier shadows). Base alphas for dark.
export type ShadowToken = 'card' | 'panel' | 'hero'

export const SHADOW_DARK: Record<ShadowToken, string> = {
  card:  '0 2px 10px rgba(0,0,0,0.28)',
  panel: '0 10px 36px rgba(0,0,0,0.40)',
  hero:  '0 28px 72px rgba(0,0,0,0.52)',
}

export const SHADOW_LIGHT: Record<ShadowToken, string> = {
  card:  '0 1px 4px rgba(15,23,42,0.06), 0 2px 12px rgba(15,23,42,0.05)',
  panel: '0 8px 28px rgba(15,23,42,0.10)',
  hero:  '0 24px 60px rgba(15,23,42,0.14)',
}

// ── Motion ──────────────────────────────────────────────────────────────────────
// Premium, restrained timing. Cubic-bezier easings tuned for editorial reveals.
export const EASE = {
  out:      [0.22, 1, 0.36, 1] as const,        // decisive ease-out (hero numbers)
  inOut:    [0.65, 0, 0.35, 1] as const,
  entrance: [0.25, 0.46, 0.45, 0.94] as const,  // slide transitions
}

export const DUR = {
  fast: 0.3,
  base: 0.45,
  slow: 0.6,
}

export const STAGGER = 0.08
