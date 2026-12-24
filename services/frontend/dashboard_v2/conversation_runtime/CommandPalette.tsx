'use client'

import { useEffect, useMemo, useRef, useState } from 'react'
import { Command, CornerDownLeft, Sparkles, Undo2, Search } from 'lucide-react'
import type { DashboardSchema } from '@/shared/schema_types/dashboard'
import type { RuntimeNarrative } from '@/shared/utilities/api'
import { cn } from '@/shared/utilities/cn'
import { buildContext, parseIntent } from './intentParser'
import { suggest } from './suggestionEngine'
import { executeIntent, undoLast } from './runtimeActions'
import { useConversationMemory } from './conversationMemory'
import { explain, type ExplainCtx } from './explanationEngine'
import { useInteractionStore } from '@/dashboard_v2/runtime/interactionStore'
import type { CognitionMode, FocusTarget, ParsedIntent } from './types'

interface CommandPaletteProps {
  schema: DashboardSchema | undefined
  narrative?: RuntimeNarrative
  currentMode?: CognitionMode
  hasActiveFilters: boolean
  rowCount?: number
  totalRows?: number
  onFocus?: (target: FocusTarget) => void
}

interface Item { key: string; label: string; hint?: string; intent: ParsedIntent; kind: 'primary' | 'suggestion' }

const ACTION_COLOR: Record<string, string> = {
  filter: 'bg-primary/15 text-primary border-primary/30',
  compare: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  drilldown: 'bg-primary/15 text-primary border-primary/30',
  clear: 'bg-zinc-500/15 text-zinc-300 border-zinc-500/30',
  cognition: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  archetype: 'bg-violet-500/15 text-violet-300 border-violet-500/30',
  focus: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
  unknown: 'bg-zinc-700/30 text-zinc-400 border-zinc-700',
}

export function CommandPalette({ schema, narrative, currentMode = 'medium', hasActiveFilters, rowCount, totalRows, onFocus }: CommandPaletteProps) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [sel, setSel] = useState(0)
  const [explanation, setExplanation] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const historyLen = useConversationMemory((s) => s.history.length)
  const filters = useInteractionStore((s) => s.filters)

  const ctx = useMemo(() => buildContext(schema, currentMode), [schema, currentMode])

  // Global ⌘K / Ctrl+K to toggle, Esc to close.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setOpen((o) => !o)
      } else if (e.key === 'Escape') {
        setOpen(false)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  useEffect(() => {
    if (open) { setQuery(''); setSel(0); setTimeout(() => inputRef.current?.focus(), 30) }
  }, [open])

  const parsed = useMemo(() => parseIntent(query, ctx), [query, ctx])
  const suggestions = useMemo(() => suggest(ctx, narrative, hasActiveFilters), [ctx, narrative, hasActiveFilters])

  const items: Item[] = useMemo(() => {
    const list: Item[] = []
    if (query.trim() && parsed.action !== 'unknown') {
      list.push({ key: 'primary', label: parsed.description, intent: parsed, kind: 'primary' })
    }
    const q = query.trim().toLowerCase()
    const matched = suggestions.filter((s) => !q || s.label.toLowerCase().includes(q))
    // Always show options: if the query matched none, fall back to all suggestions.
    for (const s of (matched.length ? matched : suggestions)) {
      list.push({ key: s.id, label: s.label, hint: s.hint, intent: s.intent, kind: 'suggestion' })
    }
    return list
  }, [query, parsed, suggestions])

  useEffect(() => { setSel(0); setExplanation(null) }, [query])

  const run = (item?: Item) => {
    const target = item ?? items[sel]
    if (!target) return
    // "Explain" renders inline and keeps the palette open; everything else acts + closes.
    if (target.intent.action === 'explain') {
      const ectx: ExplainCtx = { narrative, filters, rowCount, totalRows }
      setExplanation(explain(target.intent.explainTarget ?? 'archetype', ectx))
      return
    }
    executeIntent(target.intent, { onFocus })
    setOpen(false)
  }

  if (!open) {
    return (
      <button
        onClick={() => setOpen(true)}
        className="fixed bottom-3 left-1/2 -translate-x-1/2 z-40 flex items-center gap-2 px-3 py-1.5 rounded-full border border-border bg-card/90 backdrop-blur shadow-lg text-xs text-muted-foreground hover:text-foreground hover:border-primary/40 transition-colors"
      >
        <Sparkles size={13} className="text-primary" />
        Ask the dashboard
        <kbd className="flex items-center gap-0.5 text-[10px] font-mono bg-muted/50 px-1.5 py-0.5 rounded">
          <Command size={9} />K
        </kbd>
      </button>
    )
  }

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-[12vh] px-4" onMouseDown={() => setOpen(false)}>
      <div className="absolute inset-0 bg-black/50 backdrop-blur-sm" />
      <div
        className="relative w-full max-w-xl rounded-xl border border-zinc-700 bg-zinc-900/95 backdrop-blur shadow-2xl overflow-hidden"
        onMouseDown={(e) => e.stopPropagation()}
      >
        {/* Input */}
        <div className="flex items-center gap-2 px-4 py-3 border-b border-zinc-800">
          <Search size={15} className="text-zinc-500 shrink-0" />
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'ArrowDown') { e.preventDefault(); setSel((s) => Math.min(s + 1, items.length - 1)) }
              else if (e.key === 'ArrowUp') { e.preventDefault(); setSel((s) => Math.max(s - 1, 0)) }
              else if (e.key === 'Enter') { e.preventDefault(); run() }
            }}
            placeholder='Ask analytically — "compare north and south", "revenue over 4000", "switch to detailed"'
            className="flex-1 bg-transparent text-sm text-zinc-100 placeholder:text-zinc-600 outline-none"
          />
        </div>

        {/* Interpreted-as preview */}
        {query.trim() && (
          <div className="px-4 py-2 border-b border-zinc-800/70 flex items-center gap-2 flex-wrap">
            <span className="text-[10px] uppercase tracking-wider text-zinc-600">interpreted as</span>
            <IntentChips intent={parsed} />
            {parsed.action !== 'unknown' && (
              <span className="ml-auto text-[10px] text-zinc-600">{Math.round(parsed.confidence * 100)}% match</span>
            )}
          </div>
        )}

        {/* Inline explanation (from a "why?" command) */}
        {explanation && (
          <div className="mx-4 my-2 rounded-lg border border-primary/30 bg-primary/5 p-3 text-[12px] leading-relaxed text-zinc-200">
            {explanation}
          </div>
        )}

        {/* Items */}
        <div className="max-h-72 overflow-auto py-1">
          {items.length === 0 ? (
            <div className="px-4 py-6 text-center text-xs text-zinc-600">
              No matching action. Try a region, a metric, or “compare …”.
            </div>
          ) : items.map((item, i) => (
            <button
              key={item.key + i}
              onMouseEnter={() => setSel(i)}
              onClick={() => run(item)}
              className={cn(
                'w-full flex items-center gap-2.5 px-4 py-2 text-left',
                i === sel ? 'bg-zinc-800/80' : 'hover:bg-zinc-800/40',
              )}
            >
              {item.kind === 'primary'
                ? <CornerDownLeft size={13} className="text-primary shrink-0" />
                : <Sparkles size={12} className="text-zinc-600 shrink-0" />}
              <span className="text-sm text-zinc-200">{item.label}</span>
              {item.hint && <span className="text-[11px] text-zinc-500">· {item.hint}</span>}
              {item.kind === 'primary' && <span className="ml-auto text-[10px] text-zinc-600">run</span>}
            </button>
          ))}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between px-4 py-2 border-t border-zinc-800 text-[10px] text-zinc-600">
          <div className="flex items-center gap-3">
            <span><kbd className="font-mono">↑↓</kbd> navigate</span>
            <span><kbd className="font-mono">↵</kbd> run</span>
            <span><kbd className="font-mono">esc</kbd> close</span>
          </div>
          <button
            disabled={historyLen === 0}
            onClick={() => { undoLast() }}
            className={cn('flex items-center gap-1 transition-colors', historyLen > 0 ? 'text-zinc-400 hover:text-zinc-100' : 'opacity-40')}
          >
            <Undo2 size={11} /> undo{historyLen > 0 ? ` (${historyLen})` : ''}
          </button>
        </div>
      </div>
    </div>
  )
}

function IntentChips({ intent }: { intent: ParsedIntent }) {
  const chips: { text: string; cls?: string }[] = [
    { text: intent.action, cls: ACTION_COLOR[intent.action] },
  ]
  if (intent.field) chips.push({ text: intent.field })
  if (intent.values?.length) chips.push({ text: intent.values.join(' · ') })
  if (intent.range) {
    const r = intent.range
    chips.push({ text: `${r.field} ${r.min ?? ''}${r.min != null && r.max != null ? '–' : ''}${r.max ?? ''}`.trim() })
  }
  if (intent.mode) chips.push({ text: intent.mode })
  if (intent.archetype) chips.push({ text: intent.archetype.replace('_', ' ') })
  if (intent.focus) chips.push({ text: intent.focus })

  return (
    <div className="flex items-center gap-1.5 flex-wrap">
      {chips.map((c, i) => (
        <span
          key={i}
          className={cn(
            'text-[11px] px-1.5 py-0.5 rounded border font-mono',
            c.cls ?? 'bg-zinc-800 text-zinc-300 border-zinc-700',
          )}
        >
          {c.text}
        </span>
      ))}
    </div>
  )
}
