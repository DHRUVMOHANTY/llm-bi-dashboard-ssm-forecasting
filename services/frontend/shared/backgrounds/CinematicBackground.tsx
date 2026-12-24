'use client'

// ── Cinematic Background System ───────────────────────────────────────────────────
//
// The single biggest "premium / wow" lever: slides and dashboards stop being flat
// rectangles. A BackgroundSpec is a composited stack of effect layers (spotlight glow,
// mood mesh, faint grid, vignette, film grain) resolved deterministically from the
// theme + visual cognition. Pure CSS/SVG — GPU-cheap, static, no per-frame work.

export interface BackgroundSpec {
  base: string
  /** CSS gradient layers, composited front-to-back */
  layers: string[]
  /** 0–1 edge darkening */
  vignette: number
  /** 0–1 film-grain opacity */
  grain: number
  /** faint analytical grid (operational / low-cinematic registers) */
  grid: { color: string; size: number } | null
  isDark: boolean
}

/** hex (#rgb/#rrggbb) + alpha → rgba(); passes through non-hex values. */
export function withAlpha(color: string, a: number): string {
  if (!color || color[0] !== '#') return color
  let h = color.slice(1)
  if (h.length === 3) h = h.split('').map((c) => c + c).join('')
  const r = parseInt(h.slice(0, 2), 16)
  const g = parseInt(h.slice(2, 4), 16)
  const b = parseInt(h.slice(4, 6), 16)
  return `rgba(${r}, ${g}, ${b}, ${a})`
}

// A reusable SVG grain filter (turbulence). One instance covers the surface.
function Grain({ opacity }: { opacity: number }) {
  if (opacity <= 0.001) return null
  return (
    <svg
      aria-hidden
      style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', opacity, mixBlendMode: 'overlay', pointerEvents: 'none' }}
    >
      <filter id="cine-grain">
        <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" stitchTiles="stitch" />
        <feColorMatrix type="saturate" values="0" />
      </filter>
      <rect width="100%" height="100%" filter="url(#cine-grain)" />
    </svg>
  )
}

export function CinematicBackground({ spec }: { spec: BackgroundSpec }) {
  const vignetteColor = spec.isDark ? '0,0,0' : '15,23,42'
  return (
    <div aria-hidden style={{ position: 'absolute', inset: 0, overflow: 'hidden', pointerEvents: 'none' }}>
      {/* Base fill */}
      <div style={{ position: 'absolute', inset: 0, background: spec.base }} />

      {/* Effect gradient layers */}
      {spec.layers.length > 0 && (
        <div style={{ position: 'absolute', inset: 0, background: spec.layers.join(', ') }} />
      )}

      {/* Faint analytical grid */}
      {spec.grid && (
        <div
          style={{
            position: 'absolute', inset: 0,
            backgroundImage: `linear-gradient(${spec.grid.color} 1px, transparent 1px), linear-gradient(90deg, ${spec.grid.color} 1px, transparent 1px)`,
            backgroundSize: `${spec.grid.size}px ${spec.grid.size}px`,
            maskImage: 'radial-gradient(ellipse at center, black 55%, transparent 100%)',
            WebkitMaskImage: 'radial-gradient(ellipse at center, black 55%, transparent 100%)',
          }}
        />
      )}

      {/* Vignette */}
      {spec.vignette > 0.01 && (
        <div
          style={{
            position: 'absolute', inset: 0,
            background: `radial-gradient(ellipse 90% 80% at 50% 45%, transparent 50%, rgba(${vignetteColor}, ${spec.vignette}) 100%)`,
          }}
        />
      )}

      {/* Film grain */}
      <Grain opacity={spec.grain} />
    </div>
  )
}
