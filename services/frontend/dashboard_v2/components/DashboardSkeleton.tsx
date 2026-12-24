'use client'

// Shimmer skeleton that mirrors the dashboard's actual grid structure.
// Shown while the DashboardSchema is being fetched.
// Layout matches: 1 section header → 4 KPIs → 1 section header → 2 charts → insights row → table
//
// DS V3: built on the shared token-aware Skeleton primitive (theme-adaptive shimmer that is
// visible on BOTH light and dark, and accepts `style`) instead of a local div with a
// white-tinted gradient that vanished on the light Boardroom theme.
import { Skeleton as Shimmer } from '@/shared/ui/Skeleton'

export function DashboardSkeleton() {
  return (
    <div className="p-4 space-y-4">
      {/* Section divider */}
      <div className="flex items-center gap-3 py-1">
        <Shimmer className="h-px flex-1" />
        <Shimmer className="h-3 w-32" />
        <Shimmer className="h-px flex-1" />
      </div>

      {/* KPI row — 4 cards */}
      <div className="grid grid-cols-4 gap-3.5">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="rounded-xl border border-border bg-card/40 p-4 space-y-3">
            <Shimmer className="h-2.5 w-20" />
            <Shimmer className="h-7 w-28" />
            <Shimmer className="h-2 w-16" />
            <Shimmer className="h-5 w-full mt-2" />
          </div>
        ))}
      </div>

      {/* Section divider */}
      <div className="flex items-center gap-3 py-1 pt-2">
        <Shimmer className="h-px flex-1" />
        <Shimmer className="h-3 w-36" />
        <Shimmer className="h-px flex-1" />
      </div>

      {/* Charts row — 8+4 col split */}
      <div className="grid grid-cols-12 gap-3.5">
        <div className="col-span-8 rounded-xl border border-border bg-card/40 p-4 space-y-3" style={{ height: 260 }}>
          <Shimmer className="h-3 w-40" />
          <Shimmer className="h-2 w-24" />
          <Shimmer className="flex-1 w-full mt-2" style={{ height: 180 }} />
        </div>
        <div className="col-span-4 rounded-xl border border-border bg-card/40 p-4 space-y-3" style={{ height: 260 }}>
          <Shimmer className="h-3 w-28" />
          <Shimmer className="h-2 w-20" />
          <Shimmer className="w-36 h-36 rounded-full mx-auto mt-4" />
        </div>
      </div>

      {/* Charts row 2 — 7+5 col split */}
      <div className="grid grid-cols-12 gap-3.5">
        <div className="col-span-7 rounded-xl border border-border bg-card/40 p-4 space-y-3" style={{ height: 240 }}>
          <Shimmer className="h-3 w-36" />
          <Shimmer className="flex-1 w-full mt-2" style={{ height: 170 }} />
        </div>
        <div className="col-span-5 rounded-xl border border-border bg-card/40 p-4 space-y-3" style={{ height: 240 }}>
          <Shimmer className="h-3 w-32" />
          <Shimmer className="flex-1 w-full mt-2" style={{ height: 170 }} />
        </div>
      </div>

      {/* Insights row — 3 equal cards */}
      <div className="grid grid-cols-3 gap-3.5">
        {Array.from({ length: 3 }).map((_, i) => (
          <div key={i} className="rounded-xl border border-border bg-card/40 p-4 space-y-2" style={{ height: 120 }}>
            <Shimmer className="h-2.5 w-20" />
            <Shimmer className="h-2 w-full" />
            <Shimmer className="h-2 w-4/5" />
            <Shimmer className="h-2 w-3/5" />
          </div>
        ))}
      </div>

      {/* Table */}
      <div className="rounded-xl border border-border bg-card/40 p-4 space-y-3" style={{ height: 200 }}>
        <div className="grid grid-cols-5 gap-3 mb-2">
          {Array.from({ length: 5 }).map((_, i) => (
            <Shimmer key={i} className="h-2.5" />
          ))}
        </div>
        {Array.from({ length: 5 }).map((_, row) => (
          <div key={row} className="grid grid-cols-5 gap-3">
            {Array.from({ length: 5 }).map((_, col) => (
              <Shimmer key={col} className="h-2" />
            ))}
          </div>
        ))}
      </div>
    </div>
  )
}
