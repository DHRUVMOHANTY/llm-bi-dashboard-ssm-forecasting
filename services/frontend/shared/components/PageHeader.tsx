import type { ReactNode } from 'react'

// Shared page header — consistent title rhythm + optional count pill / action across pages.
export function PageHeader({
  title, subtitle, count, countLabel, action,
}: {
  title: string
  subtitle?: string
  count?: number
  countLabel?: string
  action?: ReactNode
}) {
  return (
    <div className="flex items-end justify-between gap-4 mb-7">
      <div className="min-w-0">
        <h1 className="font-display text-[22px] font-semibold text-foreground tracking-display leading-tight">{title}</h1>
        {subtitle && <p className="text-[12.5px] text-muted-foreground mt-1">{subtitle}</p>}
      </div>
      <div className="flex items-center gap-2.5 shrink-0">
        {action}
        {count !== undefined && (
          <span className="text-[11px] font-mono text-muted-foreground bg-muted/40 border border-border px-2.5 py-1 rounded-full">
            {count} {countLabel}
          </span>
        )}
      </div>
    </div>
  )
}
