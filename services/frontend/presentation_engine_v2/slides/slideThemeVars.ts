// ── Slide-scoped theme CSS variables ────────────────────────────────────────────────
//
// Shared, token-class components (DecisionLayerPanel, LeadershipDecisionCard, …) style
// themselves via Tailwind tokens like `text-foreground` / `border-border`, which resolve to
// the GLOBAL :root CSS vars (the app theme). When such a component is embedded inside a deck
// slide, that's wrong: the slide is themed by its OWN SlideTheme (which may be light while the
// app is dark, or vice-versa), so the global vars produce washed-out / illegible text.
//
// This maps a SlideTheme onto the same CSS-var names the tokens expect, so a wrapper carrying
// these vars makes every embedded token-class component inherit the SLIDE's theme. One place,
// fixes every shared component used inside slides, for any slide theme.

import type { CSSProperties } from 'react'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import { hexToHsl } from '@/shared/theme_engine/loader'

// Only 6-digit hex can be converted to HSL channels; anything else (gradient, rgba) is skipped
// so the global value is inherited rather than a broken one injected.
function hsl(v: string | undefined): string | null {
  return typeof v === 'string' && /^#[0-9a-fA-F]{6}$/.test(v) ? hexToHsl(v) : null
}

/**
 * CSS custom properties that re-point the semantic Tailwind tokens at a SlideTheme.
 * Spread onto a wrapper's `style`; everything inside then themes to the slide, not the app.
 */
export function slideThemeVars(t: SlideTheme): CSSProperties {
  const out: Record<string, string> = {}
  const set = (name: string, value: string | undefined) => {
    const c = hsl(value)
    if (c) out[name] = c
  }
  set('--background', t.background)
  set('--foreground', t.foreground)
  set('--card', t.surface)
  set('--card-foreground', t.foreground)
  set('--popover', t.surface)
  set('--popover-foreground', t.foreground)
  set('--muted', t.surface)
  set('--muted-foreground', t.muted)
  set('--secondary', t.surface)
  set('--secondary-foreground', t.foreground)
  set('--primary', t.accent)
  set('--primary-foreground', t.background)
  set('--accent', t.accent)
  set('--accent-foreground', t.background)
  set('--border', t.border)
  set('--input', t.border)
  set('--ring', t.accent)
  set('--destructive', t.danger)
  set('--success', t.success)
  set('--warning', t.warning)
  return out as CSSProperties
}
