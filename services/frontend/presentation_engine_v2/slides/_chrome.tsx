'use client'

// ── Shared slide chrome (DS V3 — "Style owns chrome") ───────────────────────────────
// The top accent bar and the per-slide page-number footer are structural decoration that
// USED to be hand-stamped onto every content slide — the "every slide wears the same
// costume" template tell. They are now a single shared, self-gating pair driven by the
// resolved chrome policy (ds.chrome). A sparse keynote/board register hides them; an
// analytical consulting register keeps the footer. The cover (Hero) and chapter dividers
// (Section) render their own brand chrome directly and do NOT use these.

import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'

export function SlideAccentBar({ ds, theme, height }: { ds: DesignSystem; theme: SlideTheme; height?: number }) {
  if (!ds.chrome.accentBar) return null
  // Aurora: the accent is a single solid colour, never a gradient — even as chrome.
  return <div className="shrink-0" style={{ height: height ?? ds.accentBarH, background: theme.accent }} />
}

export function SlideFooter({
  ds, theme, slideNumber, totalSlides, height = 40,
}: {
  ds: DesignSystem
  theme: SlideTheme
  slideNumber: number
  totalSlides: number
  height?: number
}) {
  if (!ds.chrome.slideFooter) return null
  return (
    <div
      style={{
        padding: '8px 48px',
        height,
        borderTop: `1px solid ${theme.border}`,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'flex-end',
        flexShrink: 0,
        marginTop: 'auto',
      }}
    >
      <span style={{ ...ds.type.micro, color: theme.muted, opacity: 0.5, fontVariantNumeric: 'tabular-nums' }}>
        {slideNumber} / {totalSlides}
      </span>
    </div>
  )
}
