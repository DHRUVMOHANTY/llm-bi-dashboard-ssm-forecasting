'use client'

// Phase 62B — the Slide Composer's one shared visual primitive: a labeled panel for an
// already-computed field (business implication, recommendation, a distribution contributor).
// Shared by ChartSlide / ForecastSlide so composed content reads consistently wherever it lands.

import type { ReactNode } from 'react'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'

interface ComposedCardProps {
  ds: DesignSystem
  t: SlideTheme
  label: string
  accent?: boolean
  /** Phase 62C — a list-shaped card (e.g. Evidence) needs a block wrapper, not the default `<p>`,
   * since a list of bullets cannot legally nest inside a paragraph. */
  block?: boolean
  children: ReactNode
}

export function ComposedCard({ ds, t, label, accent, block, children }: ComposedCardProps) {
  const tint = accent ? t.accent : t.muted
  return (
    <div
      style={{
        flex: '1 1 220px',
        minWidth: 200,
        backgroundColor: accent ? `${t.accent}0d` : t.surface,
        border: `1px solid ${accent ? `${t.accent}30` : t.border}`,
        borderRadius: ds.radius.md,
        padding: '14px 18px',
      }}
    >
      <span style={{ ...ds.type.label, fontSize: 10, color: tint, display: 'block', marginBottom: 6 }}>
        {label}
      </span>
      {block ? (
        <div style={{ ...ds.type.caption, lineHeight: 1.6, color: t.foreground, opacity: 0.92 }}>
          {children}
        </div>
      ) : (
        <p style={{ ...ds.type.caption, lineHeight: 1.6, color: t.foreground, opacity: 0.92, margin: 0 }}>
          {children}
        </p>
      )}
    </div>
  )
}

/** Phase 62C — shared bullet list for an Evidence card: 2-4 already-computed sentences. */
export function EvidenceList({ items }: { items: string[] }) {
  return (
    <ul style={{ margin: 0, paddingLeft: 16, display: 'flex', flexDirection: 'column', gap: 4 }}>
      {items.map((it, i) => (
        <li key={i}>{it}</li>
      ))}
    </ul>
  )
}
