'use client'

import { useState } from 'react'
import { Activity, ChevronDown, ChevronUp, MousePointerClick, SlidersHorizontal } from 'lucide-react'
import { useInteractionStore } from './interactionStore'
import { cn } from '@/shared/utilities/cn'

interface RuntimeHealthProps {
  rowCount?: number
  totalRows?: number
  loading?: boolean
  timings?: Record<string, number>
  recomputeCount?: number
  archetype?: string
}

const TIMING_LABELS: Record<string, string> = {
  parse: 'parse',
  widget_recompute: 'widgets',
  narrative: 'narrative',
}

/**
 * Dev-only runtime health overlay. Surfaces the live interaction state, recompute
 * traces, timings, and invalidation count — the debugging window into the runtime.
 * Never rendered in production builds.
 */
export function RuntimeHealth(props: RuntimeHealthProps) {
  const [open, setOpen] = useState(false)
  const filters = useInteractionStore((s) => s.filters)
  const sources = useInteractionStore((s) => s.sources)

  if (process.env.NODE_ENV === 'production') return null

  const { rowCount, totalRows, loading, timings, recomputeCount, archetype } = props
  const entries = Object.entries(filters)
  const totalMs = timings ? Object.values(timings).reduce((a, b) => a + b, 0) : 0
  const maxMs = timings ? Math.max(1, ...Object.values(timings)) : 1

  return (
    <div className="fixed bottom-3 right-3 z-50 font-mono text-[11px] select-none">
      <button
        onClick={() => setOpen((o) => !o)}
        className={cn(
          'flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border shadow-lg backdrop-blur',
          'bg-zinc-900/90 border-zinc-700 text-zinc-200 hover:border-primary/50',
        )}
      >
        <Activity size={12} className={loading ? 'text-amber-400 animate-pulse' : 'text-emerald-400'} />
        runtime
        {entries.length > 0 && (
          <span className="text-primary">· {entries.length} filter{entries.length > 1 ? 's' : ''}</span>
        )}
        {open ? <ChevronDown size={12} /> : <ChevronUp size={12} />}
      </button>

      {open && (
        <div className="mt-1.5 w-72 rounded-lg border border-zinc-700 bg-zinc-900/95 backdrop-blur shadow-xl p-3 space-y-3 text-zinc-300">
          {/* Selection scope */}
          <Row label="rows">
            {typeof rowCount === 'number' && typeof totalRows === 'number'
              ? <span><span className="text-zinc-100">{rowCount.toLocaleString()}</span> / {totalRows.toLocaleString()}{' '}
                  <span className="text-zinc-500">({totalRows ? Math.round((rowCount / totalRows) * 100) : 100}%)</span></span>
              : <span className="text-zinc-500">full</span>}
          </Row>
          <Row label="recomputes">
            <span className="text-zinc-100">{recomputeCount ?? 0}</span>
            {loading && <span className="text-amber-400 ml-2">recomputing…</span>}
          </Row>
          {archetype && (
            <Row label="archetype"><span className="text-violet-300">{archetype}</span></Row>
          )}

          {/* Active filters */}
          <div>
            <div className="text-zinc-500 uppercase tracking-wider text-[9px] mb-1">active filters</div>
            {entries.length === 0
              ? <div className="text-zinc-600">none</div>
              : <div className="space-y-1">
                  {entries.map(([field, value]) => (
                    <div key={field} className="flex items-center gap-1.5">
                      {sources[field] === 'chart'
                        ? <MousePointerClick size={10} className="text-violet-400 shrink-0" />
                        : <SlidersHorizontal size={10} className="text-primary shrink-0" />}
                      <span className="text-zinc-100">{field}</span>
                      <span className="text-zinc-500 truncate">{fmt(value)}</span>
                    </div>
                  ))}
                </div>}
          </div>

          {/* Timings */}
          {timings && Object.keys(timings).length > 0 && (
            <div>
              <div className="text-zinc-500 uppercase tracking-wider text-[9px] mb-1">
                last recompute · {Math.round(totalMs)}ms
              </div>
              <div className="space-y-1">
                {Object.entries(timings).map(([k, ms]) => (
                  <div key={k} className="flex items-center gap-2">
                    <span className="w-16 shrink-0 text-zinc-400">{TIMING_LABELS[k] ?? k}</span>
                    <div className="flex-1 h-1.5 rounded bg-zinc-800 overflow-hidden">
                      <div className="h-full bg-primary/70" style={{ width: `${(ms / maxMs) * 100}%` }} />
                    </div>
                    <span className="w-12 text-right text-zinc-300">{Math.round(ms)}ms</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-zinc-500">{label}</span>
      <span>{children}</span>
    </div>
  )
}

function fmt(value: unknown): string {
  if (Array.isArray(value)) return value.length <= 2 ? value.join(',') : `${value.length} sel`
  if (value && typeof value === 'object') {
    const o = value as Record<string, unknown>
    if ('start' in o || 'end' in o) return `${o.start ?? '…'}→${o.end ?? '…'}`
    if ('min' in o || 'max' in o) return `${o.min ?? '…'}–${o.max ?? '…'}`
  }
  return String(value)
}
