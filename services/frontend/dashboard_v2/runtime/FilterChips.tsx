'use client'

import { X, MousePointerClick, SlidersHorizontal } from 'lucide-react'
import type { FilterSchema } from '@/shared/schema_types/dashboard'
import { useInteractionStore, type FilterValue } from './interactionStore'
import { cn } from '@/shared/utilities/cn'

function fieldLabel(field: string, specs: FilterSchema[]): string {
  const spec = specs.find((f) => f.field === field)
  if (spec?.label) return spec.label
  return field.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
}

function valueDisplay(value: FilterValue): string {
  if (value == null) return ''
  if (Array.isArray(value)) return value.length <= 2 ? value.join(', ') : `${value.length} selected`
  if (typeof value === 'object') {
    const o = value as Record<string, unknown>
    if ('start' in o || 'end' in o) return `${o.start ?? '…'} → ${o.end ?? '…'}`
    if ('min' in o || 'max' in o) return `${o.min ?? '…'} – ${o.max ?? '…'}`
  }
  return String(value)
}

/** Active-selection chips. The investigative trail of the current view. */
export function FilterChips({ specs }: { specs: FilterSchema[] }) {
  const filters = useInteractionStore((s) => s.filters)
  const sources = useInteractionStore((s) => s.sources)
  const removeFilter = useInteractionStore((s) => s.removeFilter)
  const clear = useInteractionStore((s) => s.clear)
  const cognitionMode = useInteractionStore((s) => s.cognitionMode)
  const archetypeOverride = useInteractionStore((s) => s.archetypeOverride)
  const setCognitionMode = useInteractionStore((s) => s.setCognitionMode)
  const setArchetypeOverride = useInteractionStore((s) => s.setArchetypeOverride)

  const entries = Object.entries(filters)
  if (entries.length === 0 && !cognitionMode && !archetypeOverride) return null

  return (
    <div className="flex items-center gap-2 px-4 py-2 border-b border-border bg-background/40 flex-wrap">
      <span className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground/60 shrink-0">
        Active view
      </span>

      {/* Conversational overrides — cognition mode / forced archetype */}
      {cognitionMode && (
        <button
          onClick={() => setCognitionMode(null)}
          className="group flex items-center gap-1.5 text-[11px] pl-2 pr-1.5 py-0.5 rounded-full border bg-emerald-500/10 text-emerald-300 border-emerald-500/30 hover:bg-emerald-500/20 transition-colors"
          title="Reset cognition mode"
        >
          <span className="font-medium">mode</span>
          <span className="opacity-80 capitalize">{cognitionMode}</span>
          <X size={11} className="opacity-50 group-hover:opacity-100" />
        </button>
      )}
      {archetypeOverride && (
        <button
          onClick={() => setArchetypeOverride(null)}
          className="group flex items-center gap-1.5 text-[11px] pl-2 pr-1.5 py-0.5 rounded-full border bg-violet-500/10 text-violet-300 border-violet-500/30 hover:bg-violet-500/20 transition-colors"
          title="Reset narrative frame"
        >
          <span className="font-medium">frame</span>
          <span className="opacity-80">{archetypeOverride.replace('_', ' ')}</span>
          <X size={11} className="opacity-50 group-hover:opacity-100" />
        </button>
      )}
      {entries.map(([field, value]) => {
        const fromChart = sources[field] === 'chart'
        return (
          <button
            key={field}
            onClick={() => removeFilter(field)}
            className={cn(
              'group flex items-center gap-1.5 text-[11px] pl-2 pr-1.5 py-0.5 rounded-full border transition-colors',
              fromChart
                ? 'bg-violet-500/10 text-violet-300 border-violet-500/30 hover:bg-violet-500/20'
                : 'bg-primary/10 text-primary border-primary/30 hover:bg-primary/20',
            )}
            title="Remove filter"
          >
            {fromChart ? <MousePointerClick size={10} /> : <SlidersHorizontal size={10} />}
            <span className="font-medium">{fieldLabel(field, specs)}</span>
            <span className="opacity-70">{valueDisplay(value)}</span>
            <X size={11} className="opacity-50 group-hover:opacity-100" />
          </button>
        )
      })}
      {entries.length + (cognitionMode ? 1 : 0) + (archetypeOverride ? 1 : 0) > 1 && (
        <button
          onClick={clear}
          className="text-[11px] text-muted-foreground hover:text-foreground transition-colors shrink-0"
        >
          Reset all
        </button>
      )}
    </div>
  )
}
