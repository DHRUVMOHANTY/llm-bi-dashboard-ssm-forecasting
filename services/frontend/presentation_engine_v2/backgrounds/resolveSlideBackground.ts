// ── Slide background resolver ─────────────────────────────────────────────────────
//
// Derives a BackgroundSpec for a slide from its theme + visual cognition, gated by the
// register's BACKDROP MODE (DS V3 — a property of the style, not a global default):
//
//   cinematic  → spotlight + mood mesh + vignette + grain   (a keynote hero glows)
//   analytical → a calm, faint spotlight + a quiet grid       (board register — restrained)
//   flat       → just the surface + a quiet grid              (consulting/operational — no drama)
//
// Previously every slide got the full cinematic treatment, so the whole deck wore one mood.
// Now the default is the restrained analytical wash; drama is opt-in via the keynote/investor
// register. The slide's own cinematicLevel still modulates intensity WITHIN the chosen mode.

import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { SlideVisual } from '@/presentation_engine_v2/visual_cognition'
import type { BackdropMode } from '@/presentation_engine_v2/design_system'
import { withAlpha, type BackgroundSpec } from '@/shared/backgrounds/CinematicBackground'

const clamp = (v: number, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, v))

export function resolveSlideBackground(
  theme: SlideTheme,
  vis: SlideVisual,
  backdrop: BackdropMode,
): BackgroundSpec {
  const c = vis.cinematicLevel
  const accent = theme.accent
  const mood = vis.moodColor
  const cinematic = backdrop === 'cinematic'
  const flat = backdrop === 'flat'
  // Spotlight intensity: full for cinematic, halved for the analytical wash, none for flat.
  const intensity = cinematic ? 1 : flat ? 0 : 0.5

  const layers: string[] = []

  if (intensity > 0) {
    // Primary spotlight — grows with cinematic intensity, biased off-center for drama.
    layers.push(
      `radial-gradient(ellipse 85% 65% at 78% 18%, ${withAlpha(accent, (0.08 + c * 0.20) * intensity)}, transparent 60%)`,
    )
    // Mood mesh + deep center wash are cinematic-only flourishes.
    if (cinematic && c >= 0.5) {
      layers.push(
        `radial-gradient(circle at 12% 88%, ${withAlpha(mood, 0.05 + c * 0.12)}, transparent 55%)`,
      )
    }
    if (cinematic && c >= 0.72) {
      layers.push(
        `radial-gradient(ellipse 120% 90% at 50% 120%, ${withAlpha(accent, 0.10)}, transparent 65%)`,
      )
    }
  }

  // Analytical + flat registers (and any low-cinematic slide) get a faint structural grid.
  const grid = !cinematic || c < 0.34
    ? { color: withAlpha(theme.foreground, theme.isDark ? 0.04 : 0.05), size: 34 }
    : null

  return {
    base: theme.background,
    layers,
    // Vignette: dramatic for cinematic, light for analytical, none for flat.
    vignette: cinematic
      ? clamp(0.18 + c * 0.42, 0, 0.62)
      : flat ? 0 : clamp(0.10 + c * 0.18, 0, 0.30),
    grain: cinematic ? clamp(0.04 + c * 0.05, 0, 0.1) : 0,
    grid,
    isDark: theme.isDark,
  }
}
