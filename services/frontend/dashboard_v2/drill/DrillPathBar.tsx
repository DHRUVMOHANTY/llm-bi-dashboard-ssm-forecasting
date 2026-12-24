'use client'

import { Layers, Globe, CalendarRange } from 'lucide-react'
import type { DrillPathSchema, DrillKind } from '@/shared/schema_types/dashboard'
import { curateDrillPaths, formatDrillPath, drillKindLabel } from './drillPaths'

// Hierarchy awareness, exposed (Phase 22.5 slice 7): a compact strip of the semantic drill
// paths the runtime detected (Category ▸ Product, Country ▸ City, Year ▸ Quarter ▸ Month),
// so the user can see how the data nests. Read-only — no major UI redesign.

const KIND_ICON: Record<DrillKind, typeof Layers> = {
  entity: Layers,
  geographic: Globe,
  time: CalendarRange,
}

export function DrillPathBar({ paths }: { paths?: DrillPathSchema[] }) {
  const curated = curateDrillPaths(paths)
  if (curated.length === 0) return null

  return (
    <div className="flex items-center gap-2 px-4 py-2 bg-card/30 backdrop-blur-sm flex-wrap">
      <span className="text-[11px] text-muted-foreground font-semibold uppercase tracking-wide shrink-0">
        Drill paths
      </span>
      {curated.map((p) => {
        const Icon = KIND_ICON[p.kind] ?? Layers
        return (
          <span
            key={p.name}
            title={`${drillKindLabel(p.kind)} hierarchy · confidence ${(p.confidence * 100).toFixed(0)}%`}
            className="flex items-center gap-1.5 text-[11px] px-2 py-0.5 rounded-full border border-border bg-muted/20 text-muted-foreground"
          >
            <Icon size={11} className="opacity-70 shrink-0" />
            <span className="text-foreground/80">{formatDrillPath(p)}</span>
          </span>
        )
      })}
    </div>
  )
}
