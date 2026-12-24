'use client'

// Cinematic backdrop for the dashboard canvas — theme + visual-mode aware. Pinned
// behind the scrolling content (absolute inset-0 inside a relative scroll container),
// so widgets float over a premium surface instead of a flat fill.

import { useTheme } from '@/shared/theme_engine/ThemeProvider'
import { useDashboardControls } from './dashboardControls'
import { CinematicBackground, withAlpha, type BackgroundSpec } from '@/shared/backgrounds/CinematicBackground'

const INTENSITY: Record<string, number> = {
  cinematic: 0.72, executive: 0.5, analytical: 0.32, operational: 0.14,
}

export function DashboardBackground() {
  const { theme } = useTheme()
  const mode = useDashboardControls((s) => s.visualMode)
  const intensity = INTENSITY[mode ?? 'analytical'] ?? 0.32

  const isDark = theme.meta.isDark
  const accent = theme.color.primary
  const accent2 = theme.color.accent

  const layers: string[] = [
    `radial-gradient(ellipse 65% 55% at 88% -5%, ${withAlpha(accent, 0.05 + intensity * 0.14)}, transparent 55%)`,
  ]
  if (intensity >= 0.45) {
    layers.push(`radial-gradient(circle at 3% 102%, ${withAlpha(accent2, 0.04 + intensity * 0.08)}, transparent 50%)`)
  }

  const grid = mode === 'operational' || intensity < 0.22
    ? { color: withAlpha(theme.color.foreground, isDark ? 0.035 : 0.05), size: 32 }
    : null

  const spec: BackgroundSpec = {
    base: 'transparent', // let the themed page background show beneath the effects
    layers,
    vignette: intensity * 0.28,
    grain: 0.025 + intensity * 0.035,
    grid,
    isDark,
  }

  return (
    <div style={{ position: 'absolute', inset: 0, zIndex: 0, pointerEvents: 'none' }}>
      <CinematicBackground spec={spec} />
    </div>
  )
}
