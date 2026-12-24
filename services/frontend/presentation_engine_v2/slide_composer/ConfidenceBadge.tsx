'use client'

// Phase 62C — the one shared confidence pill. Reads an already-computed 0-100 percentage
// (insight_graph.enrich_slides' `narrative.confidence`, or a slide's own case-level confidence
// field, e.g. entity root cause) — never recalculated, never shown when null.

import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'

interface ConfidenceBadgeProps {
  ds: DesignSystem
  t: SlideTheme
  pct: number
}

export function ConfidenceBadge({ ds, t, pct }: ConfidenceBadgeProps) {
  return (
    <span
      style={{
        ...ds.type.micro,
        fontWeight: 600,
        color: t.muted,
        backgroundColor: t.surface,
        border: `1px solid ${t.border}`,
        borderRadius: ds.radius.sm,
        padding: '4px 10px',
        whiteSpace: 'nowrap',
      }}
    >
      {pct}% confidence
    </span>
  )
}
