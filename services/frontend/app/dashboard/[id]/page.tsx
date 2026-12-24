'use client'

import { useEffect, useMemo, useRef, useState } from 'react'
import { DashboardRenderer } from '@/dashboard_v2/renderer/DashboardRenderer'
import { DashboardSkeleton } from '@/dashboard_v2/components/DashboardSkeleton'
import { DashboardErrorState } from '@/dashboard_v2/components/DashboardErrorState'
import { FilterBar } from '@/dashboard_v2/filters/FilterBar'
import { DrillPathBar } from '@/dashboard_v2/drill/DrillPathBar'
import { FilterChips } from '@/dashboard_v2/runtime/FilterChips'
import { RuntimeAnalysis } from '@/dashboard_v2/runtime/RuntimeAnalysis'
import { RuntimeHealth } from '@/dashboard_v2/runtime/RuntimeHealth'
import { CommandPalette } from '@/dashboard_v2/conversation_runtime/CommandPalette'
import { DashboardDesignButton } from '@/dashboard_v2/design/DashboardDesignButton'
import { DashboardBackground } from '@/dashboard_v2/design/DashboardBackground'
import { EDIT_ACCENT_BG, EDIT_ACCENT_SOFT } from '@/shared/design_editor/editorTokens'
import { useDashboardEditor } from '@/dashboard_v2/surface_editor/dashboardEditorStore'
import { resolveEffectiveDashboard } from '@/dashboard_v2/surface_editor/resolveEffectiveDashboard'
import { WidgetInspector } from '@/dashboard_v2/surface_editor/WidgetInspector'
import { AddWidgetControl } from '@/dashboard_v2/surface_editor/AddWidgetControl'
import { Pencil, RotateCcw, Undo2, Redo2, ChevronDown, ChevronUp, Network } from 'lucide-react'
import type { FocusTarget } from '@/dashboard_v2/conversation_runtime/types'
import { useDashboardRuntime } from '@/dashboard_v2/runtime/useDashboardRuntime'
import { useInteractionStore } from '@/dashboard_v2/runtime/interactionStore'
import { useDashboard } from '@/shared/hooks/useDashboard'
import { scoreDashboardUX } from '@/dashboard_v2/runtime/dashboardUXScore'
import { useDebug } from '@/shared/utilities/debug'

export default function DashboardViewPage({
  params,
}: {
  params: { id: string }
}) {
  const { id } = params
  const { data: schema, isLoading, isError, error, refetch } = useDashboard(id)

  // ── Centralized interaction layer ────────────────────────────────────────────
  const filters = useInteractionStore((s) => s.filters)
  const setFilter = useInteractionStore((s) => s.setFilter)
  const toggleCrossfilter = useInteractionStore((s) => s.toggleCrossfilter)
  const clear = useInteractionStore((s) => s.clear)
  const cognitionMode = useInteractionStore((s) => s.cognitionMode)

  // Content scroll container — the "focus" intent scrolls to a widget group.
  const contentRef = useRef<HTMLDivElement>(null)
  const focusGroup = (target: FocusTarget) => {
    const el = contentRef.current
    if (!el) return
    const pos: Record<FocusTarget, number> = { kpis: 0, insights: 0.5, recommendations: 0.7, forecast: 1 }
    el.scrollTo({ top: el.scrollHeight * (pos[target] ?? 0), behavior: 'smooth' })
  }
  const currentMode = (cognitionMode ?? schema?.verbosity ?? 'medium') as 'minimal' | 'medium' | 'detailed'

  const { renderedSchema, narrative, loading, filterError, rowCount, totalRows, active, timings, recomputeCount } = useDashboardRuntime(id, schema)

  // ── Surface editor ──
  const editMode = useDashboardEditor((s) => s.editMode)
  const setEditMode = useDashboardEditor((s) => s.setEditMode)
  const selectedId = useDashboardEditor((s) => s.selectedId)
  const selectWidget = useDashboardEditor((s) => s.select)
  const dashEdits = useDashboardEditor((s) => s.dashboards[id])
  const setLayouts = useDashboardEditor((s) => s.setLayouts)
  const resetDash = useDashboardEditor((s) => s.resetDash)
  const undo = useDashboardEditor((s) => s.undo)
  const redo = useDashboardEditor((s) => s.redo)
  const past = useDashboardEditor((s) => s.past)
  const future = useDashboardEditor((s) => s.future)
  const effectiveSchema = useMemo(
    () => (renderedSchema ? resolveEffectiveDashboard(renderedSchema, dashEdits) : renderedSchema),
    [renderedSchema, dashEdits],
  )
  const selectedWidget = editMode && selectedId ? effectiveSchema?.widgets.find((w) => w.id === selectedId) : undefined

  // Inserted widgets append at the bottom of the grid (often below the fold), so a fresh
  // insert can look like "nothing changed". Scroll the new widget into view on insert.
  const addedCount = dashEdits?.added ? Object.keys(dashEdits.added).length : 0
  useEffect(() => {
    if (addedCount === 0) return
    const el = contentRef.current
    if (!el) return
    // Defer one frame so the grid has laid out the new row before we scroll.
    const t = requestAnimationFrame(() =>
      el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' }),
    )
    return () => cancelAnimationFrame(t)
  }, [addedCount])

  // ⌘Z / ⌘⇧Z (Ctrl on Windows) undo·redo — only while editing, never inside inputs.
  useEffect(() => {
    if (!editMode) return
    const onKey = (e: KeyboardEvent) => {
      if (!(e.metaKey || e.ctrlKey) || e.key.toLowerCase() !== 'z') return
      const t = e.target as HTMLElement
      if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable)) return
      e.preventDefault()
      if (e.shiftKey) redo(); else undo()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [editMode, undo, redo])

  // Active single-value (cross-filter) selections, keyed by dimension → drives chart badges.
  const activeSelections = useMemo(() => {
    const out: Record<string, string> = {}
    for (const [field, value] of Object.entries(filters)) {
      if (typeof value === 'string') out[field] = value
    }
    return out
  }, [filters])

  const hasFilters = Boolean(schema?.filters && schema.filters.length > 0)
  // Interactive filtering needs the source dataset reference (Phase 12+ schemas).
  const filteringSupported = Boolean(schema?.datasetId)
  // Progressive disclosure: drill paths hidden by default (Slice 2).
  const [showAdvanced, setShowAdvanced] = useState(false)
  const drillPathCount = schema?.drillPaths?.length ?? 0

  // Dashboard UX score — pure computation from schema (Slice 7).
  const uxScore = useMemo(() => (schema ? scoreDashboardUX(schema) : null), [schema])
  // Aurora: developer affordances are gated behind ?debug so production reads clean.
  const debug = useDebug()

  return (
    <div className="flex flex-col flex-1 min-h-0 overflow-hidden">
      {/* Header — shows real title once loaded, placeholder while loading */}
      <div className="flex items-center justify-between px-5 py-3 border-b border-border bg-card/60 backdrop-blur-sm shrink-0">
        <div className="min-w-0">
          {isLoading ? (
            <div className="space-y-1">
              <div className="h-3.5 w-48 rounded bg-muted/40 animate-pulse" />
              <div className="h-2.5 w-32 rounded bg-muted/30 animate-pulse" />
            </div>
          ) : schema ? (
            <>
              <h1 className="text-sm font-semibold text-foreground truncate">{schema.title}</h1>
              {schema.description && (
                <p className="text-xs text-muted-foreground truncate">{schema.description}</p>
              )}
            </>
          ) : (
            <h1 className="text-sm font-semibold text-foreground">Dashboard</h1>
          )}
        </div>

        {schema && (
          <div className="flex items-center gap-2 shrink-0 ml-4">
            {filteringSupported && (
              <button
                onClick={() => setEditMode(!editMode)}
                title={editMode ? 'Done editing' : 'Edit dashboard'}
                className="flex items-center gap-1.5 text-xs px-2 py-0.5 rounded border transition-colors"
                style={editMode
                  ? { borderColor: 'rgba(139,92,246,0.5)', background: EDIT_ACCENT_BG, color: EDIT_ACCENT_SOFT }
                  : { borderColor: 'hsl(var(--border))', color: 'hsl(var(--muted-foreground))' }}
              >
                <Pencil size={12} />{editMode ? 'Editing' : 'Edit'}
              </button>
            )}
            {editMode && (
              <>
                <button onClick={() => undo()} disabled={past.length === 0} title="Undo (⌘Z)"
                  className="flex items-center justify-center p-1 rounded text-muted-foreground hover:text-foreground disabled:opacity-30 disabled:cursor-not-allowed">
                  <Undo2 size={13} />
                </button>
                <button onClick={() => redo()} disabled={future.length === 0} title="Redo (⌘⇧Z)"
                  className="flex items-center justify-center p-1 rounded text-muted-foreground hover:text-foreground disabled:opacity-30 disabled:cursor-not-allowed">
                  <Redo2 size={13} />
                </button>
              </>
            )}
            {editMode && dashEdits && (
              <button onClick={() => resetDash(id)} title="Discard all dashboard edits"
                className="flex items-center gap-1 text-xs px-2 py-0.5 rounded text-muted-foreground hover:text-foreground">
                <RotateCcw size={11} />Reset
              </button>
            )}
            <DashboardDesignButton />
            <span className="text-xs text-muted-foreground font-mono bg-muted/40 px-2 py-0.5 rounded">
              {schema.widgets.length} widgets
            </span>
            {debug && uxScore && (
              <span
                title={uxScore.tooltip}
                className={[
                  'text-[10.5px] font-semibold px-2 py-0.5 rounded border cursor-default select-none',
                  uxScore.overall >= 0.80
                    ? 'text-emerald-400 border-emerald-500/20 bg-emerald-500/10'
                    : uxScore.overall >= 0.60
                    ? 'text-amber-400 border-amber-500/20 bg-amber-500/10'
                    : 'text-red-400 border-red-500/20 bg-red-500/10',
                ].join(' ')}
              >
                UX {Math.round(uxScore.overall * 100)}%
              </span>
            )}
            {debug && schema.theme?.themeId && (
              <span className="text-xs bg-primary/10 text-primary font-mono px-2 py-0.5 rounded">
                {schema.theme.themeId}
              </span>
            )}
            {/* Live indicator — confirms this is real API data (dev affordance) */}
            {debug && (
              <span className="flex items-center gap-1 text-xs text-emerald-500/80">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse inline-block" />
                live
              </span>
            )}
          </div>
        )}
      </div>

      {/* Filter bar — only when the schema supports interactive filtering */}
      {schema && hasFilters && filteringSupported && (
        <FilterBar
          filters={schema.filters!}
          secondary={schema.filterSet?.secondary}
          values={filters}
          onChange={(field, value) => setFilter(field, value, 'bar')}
          onClear={clear}
          loading={loading}
          rowCount={rowCount}
          totalRows={totalRows}
        />
      )}

      {/* A filter/cross-filter recompute failed server-side — previously silent (the mutation
          had no onError), so a broken filter looked identical to "nothing selected yet." Always
          visible (not debug-gated): this is a real runtime failure, not a structural limitation. */}
      {filterError && active && (
        <div className="px-4 py-2 border-b border-border bg-red-500/5 text-[11px] text-red-500/90">
          Couldn't apply that filter — the dashboard may need to be regenerated. Showing the
          unfiltered view.
        </div>
      )}

      {/* Legacy dashboards (pre-Phase-12) carry no datasetId and can't recompute. A degradation
          notice, not a feature — gated behind ?debug so production never shows the apology. */}
      {debug && schema && hasFilters && !filteringSupported && (
        <div className="px-4 py-2 border-b border-border bg-amber-500/5 text-[11px] text-amber-500/90">
          Interactive filtering isn't available on this dashboard — regenerate it to enable filters and cross-filtering.
        </div>
      )}

      {/* Advanced Insights — drill paths behind a progressive-disclosure toggle (Slice 2).
          Hidden by default so exec summary + KPIs are the first thing the user sees. */}
      {schema && drillPathCount > 0 && (
        <div className="border-b border-border">
          <button
            onClick={() => setShowAdvanced((s) => !s)}
            className="w-full flex items-center gap-2 px-4 py-2 text-[11px] text-muted-foreground hover:text-foreground hover:bg-muted/20 transition-colors group"
          >
            <Network size={12} className="group-hover:text-primary transition-colors" />
            <span className="font-semibold uppercase tracking-wide">Advanced Insights</span>
            <span className="ml-0.5 inline-flex items-center justify-center w-4 h-4 rounded-full bg-muted/60 text-[9px] font-bold text-muted-foreground">
              {drillPathCount}
            </span>
            <span className="ml-auto opacity-50">
              {showAdvanced ? <ChevronUp size={11} /> : <ChevronDown size={11} />}
            </span>
          </button>
          {showAdvanced && <DrillPathBar paths={schema.drillPaths} />}
        </div>
      )}

      {/* Active-selection chips — the investigative trail (filter bar + cross-filters) */}
      {schema && filteringSupported && <FilterChips specs={schema.filters ?? []} />}

      {/* Live Analysis — runtime narrative cognition for the active selection */}
      {filteringSupported && active && (
        <RuntimeAnalysis
          narrative={narrative}
          loading={loading}
          filters={filters}
          rowCount={rowCount}
          totalRows={totalRows}
        />
      )}

      {/* Edit-mode hint strip + semantic insertion.
          Add-widget sits on the LEFT so the inspector panel (fixed, right edge) never
          covers it; the hint text fills the remaining space. */}
      {editMode && (
        <div className="px-4 py-1.5 border-b text-[11px] flex items-center gap-3" style={{ borderColor: 'rgba(139,92,246,0.25)', background: 'rgba(139,92,246,0.06)', color: '#b9a7f0' }}>
          <div className="shrink-0">
            <AddWidgetControl dashId={id} />
          </div>
          <span className="flex items-center gap-2 min-w-0 truncate">
            <Pencil size={11} /> Click a widget to edit · drag header to move · drag corner to resize
          </span>
        </div>
      )}

      {/* Content area — cinematic backdrop pinned behind the scrolling content */}
      <div ref={contentRef} className="flex-1 overflow-auto relative">
        <DashboardBackground />
        <div className="relative z-[1]" onClick={editMode ? () => selectWidget(null) : undefined}>
          {isLoading && <DashboardSkeleton />}

          {isError && (
            <DashboardErrorState
              dashboardId={id}
              error={error}
              onRetry={() => refetch()}
            />
          )}

          {effectiveSchema && (
            <DashboardRenderer
              schema={effectiveSchema}
              onCrossfilter={filteringSupported ? toggleCrossfilter : undefined}
              activeSelections={activeSelections}
              editMode={editMode}
              selectedId={selectedId}
              onSelectWidget={selectWidget}
              onLayoutChange={(ls) => {
                // Only persist real moves — react-grid-layout also fires this on mount.
                const cur = new Map(effectiveSchema!.layouts.map((l) => [l.widgetId, l]))
                const boxes: Record<string, { x: number; y: number; w: number; h: number }> = {}
                let changed = false
                for (const l of ls) {
                  if (l.i.startsWith('__')) continue
                  const c = cur.get(l.i)
                  if (!c || c.x !== l.x || c.y !== l.y || c.w !== l.w || c.h !== l.h) changed = true
                  boxes[l.i] = { x: l.x, y: l.y, w: l.w, h: l.h }
                }
                if (changed) setLayouts(id, boxes)
              }}
            />
          )}
        </div>
      </div>

      {/* Widget inspector */}
      {selectedWidget && (
        <WidgetInspector dashId={id} widget={selectedWidget} onClose={() => selectWidget(null)} />
      )}

      {/* Conversational analytical refinement — ⌘K command palette */}
      {schema && filteringSupported && (
        <CommandPalette
          schema={schema}
          narrative={narrative}
          currentMode={currentMode}
          hasActiveFilters={active}
          rowCount={rowCount}
          totalRows={totalRows}
          onFocus={focusGroup}
        />
      )}

      {/* Dev-only runtime health overlay — gated behind ?debug. */}
      {debug && filteringSupported && (
        <RuntimeHealth
          rowCount={rowCount}
          totalRows={totalRows}
          loading={loading}
          timings={timings}
          recomputeCount={recomputeCount}
          archetype={narrative?.archetype}
        />
      )}
    </div>
  )
}
