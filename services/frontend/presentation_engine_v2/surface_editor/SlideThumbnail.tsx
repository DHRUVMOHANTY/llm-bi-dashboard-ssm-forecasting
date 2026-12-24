'use client'

// ── Surface Editor · Live slide thumbnail ─────────────────────────────────────────
//
// A real, scaled-down render of a slide for the editor filmstrip (Gamma/Canva-style).
// Renders the actual SlideRenderer at native 1280×720 and CSS-scales it into a small
// box — so the thumbnail always matches the live slide. Non-interactive + `contain`
// to isolate layout/paint cost.

import { memo } from 'react'
import { SlideRenderer } from '@/presentation_engine_v2/slides/SlideRenderer'
import type { SlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'

const W = 1280
const H = 720

interface Props {
  slide: SlideSchema
  theme: SlideTheme
  ds: DesignSystem
  width?: number
}

export const SlideThumbnail = memo(function SlideThumbnail({ slide, theme, ds, width = 132 }: Props) {
  const scale = width / W
  return (
    <div
      style={{
        width, height: H * scale, position: 'relative', overflow: 'hidden',
        borderRadius: 6, pointerEvents: 'none', contain: 'strict', background: theme.background,
      }}
    >
      <div style={{ position: 'absolute', top: 0, left: 0, width: W, height: H, transform: `scale(${scale})`, transformOrigin: 'top left' }}>
        <SlideRenderer slide={slide} theme={theme} ds={ds} slideNumber={1} totalSlides={1} />
      </div>
    </div>
  )
})
