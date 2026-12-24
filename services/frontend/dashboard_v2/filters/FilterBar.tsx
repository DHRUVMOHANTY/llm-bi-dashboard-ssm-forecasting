'use client'

import { useState } from 'react'
import { Loader2, SlidersHorizontal, X, ChevronDown, ChevronUp } from 'lucide-react'
import type { FilterSchema } from '@/shared/schema_types/dashboard'
import { cn } from '@/shared/utilities/cn'

type FilterValue =
  | string
  | string[]
  | { start?: string; end?: string }
  | { min?: number; max?: number }
  | null

interface FilterBarProps {
  filters: FilterSchema[]
  values: Record<string, FilterValue>
  onChange: (field: string, value: FilterValue) => void
  onClear: () => void
  loading?: boolean
  rowCount?: number
  totalRows?: number
  secondary?: FilterSchema[]   // curated "more filters" — hidden until expanded
}

const FIELD_LABEL = (f: FilterSchema) =>
  f.label ?? f.field.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())

// Derive a short human-readable summary of an active filter value.
function activeLabel(filter: FilterSchema, value: FilterValue): string | null {
  if (value == null) return null
  if (typeof value === 'string') {
    return value === '' || value === 'All' ? null : value
  }
  if (Array.isArray(value)) {
    if (value.length === 0) return null
    return value.length === 1 ? value[0] : `${value.length} selected`
  }
  if (typeof value === 'object') {
    const o = value as Record<string, unknown>
    const parts: string[] = []
    if (o.start) parts.push(String(o.start))
    if (o.end) parts.push(String(o.end))
    if (o.min != null) parts.push(`≥${o.min}`)
    if (o.max != null) parts.push(`≤${o.max}`)
    return parts.length ? parts.join(' → ') : null
  }
  return null
}

export function FilterBar({
  filters, values, onChange, onClear, loading, rowCount, totalRows, secondary,
}: FilterBarProps) {
  const [open, setOpen] = useState(false)
  const [showMore, setShowMore] = useState(false)

  if (!filters || filters.length === 0) return null

  const allFilters = showMore && secondary?.length ? [...filters, ...secondary] : filters
  const moreCount = secondary?.length ?? 0

  // Compute active filters across ALL filters (primary + secondary) so the badge
  // reflects everything, not just what is currently visible.
  const allPossible = [...filters, ...(secondary ?? [])]
  const activeCount = allPossible.reduce((n, f) => {
    const lbl = activeLabel(f, values[f.field] ?? null)
    return n + (lbl ? 1 : 0)
  }, 0)

  // Chips to show in the collapsed bar — only for actually-active filters.
  const activeChips = allPossible
    .map((f) => ({ f, lbl: activeLabel(f, values[f.field] ?? null) }))
    .filter((x): x is { f: FilterSchema; lbl: string } => x.lbl !== null)

  return (
    <div className="border-b border-border bg-card/60 backdrop-blur-sm">
      {/* ── Toggle row (always visible) ───────────────────────────────── */}
      <div className="flex items-center gap-2 px-4 py-2 flex-wrap min-h-[36px]">
        <button
          onClick={() => setOpen((s) => !s)}
          className="flex items-center gap-1.5 text-[11px] text-muted-foreground hover:text-foreground transition-colors shrink-0 group"
        >
          <SlidersHorizontal size={12} className="group-hover:text-primary transition-colors" />
          <span className="font-semibold uppercase tracking-wide">Filters</span>
          {activeCount > 0 && (
            <span className="ml-0.5 inline-flex items-center justify-center w-4 h-4 rounded-full bg-primary text-white text-[9px] font-bold leading-none">
              {activeCount}
            </span>
          )}
          {open
            ? <ChevronUp size={11} className="opacity-50" />
            : <ChevronDown size={11} className="opacity-50" />}
        </button>

        {/* Active chips — visible collapsed or expanded */}
        {activeChips.map(({ f, lbl }) => (
          <span key={f.field}
            className="inline-flex items-center gap-1 pl-2 pr-1 py-0.5 rounded-full text-[10.5px] font-medium bg-primary/10 text-primary border border-primary/20">
            <span className="text-muted-foreground/70 font-normal">{FIELD_LABEL(f)}:</span>
            <span className="max-w-[100px] truncate">{lbl}</span>
            <button
              onClick={() => onChange(f.field, null)}
              className="ml-0.5 rounded-full hover:bg-primary/20 transition-colors p-0.5"
              title={`Clear ${FIELD_LABEL(f)}`}
            >
              <X size={9} />
            </button>
          </span>
        ))}

        <div className="flex items-center gap-2 ml-auto shrink-0">
          {loading && <Loader2 size={13} className="animate-spin text-primary" />}
          {activeCount > 0 && !loading && (
            <button
              onClick={onClear}
              className="flex items-center gap-1 text-[11px] text-muted-foreground hover:text-foreground transition-colors"
            >
              <X size={11} /> Clear all
            </button>
          )}
          {typeof rowCount === 'number' && typeof totalRows === 'number' && rowCount !== totalRows && (
            <span className="text-[11px] text-muted-foreground">
              <span className="text-foreground font-medium">{rowCount.toLocaleString()}</span>
              {' / '}{totalRows.toLocaleString()} rows
            </span>
          )}
        </div>
      </div>

      {/* ── Expanded controls ─────────────────────────────────────────── */}
      {open && (
        <div className="flex items-center gap-3 px-4 pb-2.5 flex-wrap border-t border-border/50 pt-2.5">
          {allFilters.map((f) => (
            <FilterControl
              key={f.id}
              filter={f}
              value={values[f.field] ?? null}
              onChange={(v) => onChange(f.field, v)}
            />
          ))}

          {moreCount > 0 && (
            <button
              onClick={() => setShowMore((s) => !s)}
              className="flex items-center gap-1 text-[11px] text-muted-foreground hover:text-foreground transition-colors shrink-0"
              title={showMore ? 'Hide additional filters' : 'Show additional filters'}
            >
              <SlidersHorizontal size={11} />
              {showMore ? 'Fewer' : `More (${moreCount})`}
            </button>
          )}
        </div>
      )}
    </div>
  )
}

// ── Per-filter control ──────────────────────────────────────────────────────────

function FilterControl({
  filter, value, onChange,
}: {
  filter: FilterSchema
  value: FilterValue
  onChange: (v: FilterValue) => void
}) {
  const label = FIELD_LABEL(filter)

  if (filter.type === 'date_range') {
    const v = (value && typeof value === 'object' && !Array.isArray(value) ? value : {}) as { start?: string; end?: string }
    return (
      <div className="flex items-center gap-1.5 shrink-0">
        <span className="text-[11px] text-muted-foreground">{label}</span>
        <input
          type="date"
          value={v.start ?? ''}
          onChange={(e) => onChange({ ...v, start: e.target.value || undefined })}
          className="bg-muted/30 border border-border rounded-md px-2 py-1 text-[11px] text-foreground outline-none focus:border-primary/50"
        />
        <span className="text-muted-foreground text-[11px]">&rarr;</span>
        <input
          type="date"
          value={v.end ?? ''}
          onChange={(e) => onChange({ ...v, end: e.target.value || undefined })}
          className="bg-muted/30 border border-border rounded-md px-2 py-1 text-[11px] text-foreground outline-none focus:border-primary/50"
        />
      </div>
    )
  }

  if (filter.type === 'dropdown') {
    const opts = filter.options ?? ['All']
    return (
      <label className="flex items-center gap-1.5 shrink-0">
        <span className="text-[11px] text-muted-foreground">{label}</span>
        <select
          value={typeof value === 'string' ? value : 'All'}
          onChange={(e) => onChange(e.target.value)}
          className="bg-muted/30 border border-border rounded-md px-2 py-1 text-[11px] text-foreground outline-none focus:border-primary/50 max-w-[160px]"
        >
          {opts.map((o) => <option key={o} value={o}>{o}</option>)}
        </select>
      </label>
    )
  }

  if (filter.type === 'slider') {
    const v = (value && typeof value === 'object' && !Array.isArray(value) ? value : {}) as { min?: number; max?: number }
    const num = (s: string) => (s === '' ? undefined : Number(s))
    return (
      <div className="flex items-center gap-1.5 shrink-0">
        <span className="text-[11px] text-muted-foreground">{label}</span>
        <input
          type="number"
          value={v.min ?? ''}
          placeholder={filter.min != null ? String(filter.min) : 'min'}
          onChange={(e) => onChange({ ...v, min: num(e.target.value) })}
          className="w-[68px] bg-muted/30 border border-border rounded-md px-2 py-1 text-[11px] text-foreground outline-none focus:border-primary/50"
        />
        <span className="text-muted-foreground text-[11px]">&ndash;</span>
        <input
          type="number"
          value={v.max ?? ''}
          placeholder={filter.max != null ? String(filter.max) : 'max'}
          onChange={(e) => onChange({ ...v, max: num(e.target.value) })}
          className="w-[68px] bg-muted/30 border border-border rounded-md px-2 py-1 text-[11px] text-foreground outline-none focus:border-primary/50"
        />
      </div>
    )
  }

  if (filter.type === 'multiselect') {
    const opts = (filter.options ?? []).filter((o) => o !== 'All')
    const selected = new Set(Array.isArray(value) ? value : [])
    const toggle = (o: string) => {
      const next = new Set(selected)
      next.has(o) ? next.delete(o) : next.add(o)
      onChange(Array.from(next))
    }
    return (
      <div className="flex items-center gap-1.5 shrink-0">
        <span className="text-[11px] text-muted-foreground">{label}</span>
        <div className="flex gap-1 flex-wrap max-w-[340px]">
          {opts.map((o) => {
            const on = selected.has(o)
            return (
              <button
                key={o}
                onClick={() => toggle(o)}
                className={cn(
                  'text-[11px] px-2 py-0.5 rounded-full border transition-colors',
                  on
                    ? 'bg-primary/15 text-primary border-primary/40 font-medium'
                    : 'bg-muted/20 text-muted-foreground border-border hover:text-foreground',
                )}
              >
                {o}
              </button>
            )
          })}
        </div>
      </div>
    )
  }

  return null
}
