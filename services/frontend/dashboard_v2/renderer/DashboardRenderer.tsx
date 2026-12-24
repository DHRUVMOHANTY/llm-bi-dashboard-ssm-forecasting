'use client'

import React, { useMemo } from 'react'
import { GridLayout, type WidgetLayout } from '@/dashboard_v2/layouts/GridLayout'
import { sortSectionLayout } from '@/dashboard_v2/layouts/sortSectionLayout'
import { useDashboardControls } from '@/dashboard_v2/design/dashboardControls'
import { getDashboardVisualMode } from '@/dashboard_v2/design/visualModes'
import { KPIWidget } from '@/dashboard_v2/widgets/KPIWidget'
import { ChartWidget } from '@/dashboard_v2/widgets/ChartWidget'
import { TableWidget } from '@/dashboard_v2/widgets/TableWidget'
import { InsightWidget } from '@/dashboard_v2/widgets/InsightWidget'
import { ForecastWidget } from '@/dashboard_v2/widgets/ForecastWidget'
import { drillHintForDimension } from '@/dashboard_v2/drill/drillPaths'
import { DecisionLayerPanel } from '@/shared/decision/DecisionLayerPanel'
import { GovernanceNotice } from '@/shared/governance/GovernanceNotice'
import { ThesisBanner, type StoryThesis } from '@/shared/story/ThesisBanner'
import type {
  DashboardSchema,
  WidgetSchema,
  KpiWidgetSchema,
  ChartWidgetSchema,
  TableWidgetSchema,
  InsightWidgetSchema,
  ForecastWidgetSchema,
  DrillPathSchema,
  AnalyticsConsistencySchema,
} from '@/shared/schema_types/dashboard'

// Section ids that hold the top KPI band across pipelines (semantic vs CSV assembler).
const KPI_BAND_SECTIONS = new Set(['kpi_overview', 'executive_summary'])

interface DashboardRendererProps {
  schema: DashboardSchema
  readOnly?: boolean
  // Cross-filter: a categorical chart click emits {dimension, value}.
  onCrossfilter?: (dimension: string, value: string) => void
  // Active cross-filter selections, keyed by dimension column — drives chart highlight.
  activeSelections?: Record<string, string>
  // ── Surface editor ──
  editMode?: boolean
  selectedId?: string | null
  onSelectWidget?: (id: string) => void
  onLayoutChange?: (layouts: { i: string; x: number; y: number; w: number; h: number }[]) => void
}

export function DashboardRenderer({
  schema, readOnly = false, onCrossfilter, activeSelections,
  editMode = false, selectedId, onSelectWidget, onLayoutChange,
}: DashboardRendererProps) {
  // O(1) widget lookup by id
  const widgetMap = useMemo(() => {
    const m = new Map<string, WidgetSchema>()
    for (const w of schema.widgets) m.set(w.id, w)
    return m
  }, [schema.widgets])

  // Stable animation index (position in widgets array, not layouts array)
  const widgetIndexMap = useMemo(() => {
    const m = new Map<string, number>()
    schema.widgets.forEach((w, i) => m.set(w.id, i))
    return m
  }, [schema.widgets])

  // Section metadata by id
  const sectionMap = useMemo(() => {
    const m = new Map<string, { id: string; title: string; description?: string }>()
    for (const s of schema.sections ?? []) m.set(s.id, s)
    return m
  }, [schema.sections])

  // DS v2 — the KPI row is the metric anchor: in view mode it's lifted OUT of the grid into a
  // dedicated strip at the very top of the page (above the decision panel), so the numbers are
  // the first thing an executive sees. Edit mode keeps them in the grid so the editor can move them.
  // The KPI band = the leading metrics, lifted into the top anchor (DS V4 reading hierarchy).
  // They live in 'kpi_overview' (semantic pipeline) or 'executive_summary' (CSV pipeline), so
  // both produce the same lead-metric anchor instead of a row of identical hero cards.
  const kpiStripWidgets = useMemo(
    () => (editMode ? [] : schema.widgets.filter(
      (w) => w.type === 'kpi' && KPI_BAND_SECTIONS.has(w.section ?? ''))),
    [schema.widgets, editMode],
  )
  const kpiStripIds = useMemo(() => new Set(kpiStripWidgets.map((w) => w.id)), [kpiStripWidgets])

  // A section whose widgets were ALL lifted into the anchor leaves no content behind — drop its
  // divider too. A mixed section (KPIs + e.g. a summary widget) keeps its divider and remainder.
  const emptiedSectionDividers = useMemo(() => {
    if (!kpiStripIds.size) return new Set<string>()
    const remaining = new Map<string, number>()
    for (const w of schema.widgets) {
      if (kpiStripIds.has(w.id)) continue
      const s = w.section ?? ''
      remaining.set(s, (remaining.get(s) ?? 0) + 1)
    }
    const empty = new Set<string>()
    for (const sec of schema.sections ?? []) {
      if ((remaining.get(sec.id) ?? 0) === 0) empty.add(`__section_${sec.id}`)
    }
    return empty
  }, [schema.widgets, schema.sections, kpiStripIds])

  // Enforce canonical section order (kpi → exec summary → forecast → theme → insights) before
  // building grid items. In view mode the KPI band is excluded (rendered as the top anchor);
  // sortSectionLayout repacks the remaining sections from the top so no gap is left behind.
  const sortedLayouts = useMemo(() => {
    // Drop orphan layout entries: a non-divider slot whose widget was removed from
    // schema.widgets upstream (dedup / vanity-count demotion) but left behind in
    // schema.layouts. Rendering these produces empty cells AND — because they carry
    // no section — they get dumped at the bottom of the grid, reserving phantom
    // whitespace below the real content. Keep section dividers; they have no widget.
    // Keep only body slots whose widget still exists and isn't lifted to the anchor.
    const body = schema.layouts.filter(
      (l) => !l.widgetId.startsWith('__section_')
        && widgetMap.has(l.widgetId)
        && !kpiStripIds.has(l.widgetId))
    // A section keeps its divider only if it still has at least one body widget.
    const sectionsWithBody = new Set<string>()
    for (const l of body) {
      const sec = widgetMap.get(l.widgetId)?.section
      if (sec) sectionsWithBody.add(sec)
    }
    const dividers = schema.layouts.filter(
      (l) => l.widgetId.startsWith('__section_')
        && !emptiedSectionDividers.has(l.widgetId)
        && sectionsWithBody.has(l.widgetId.slice('__section_'.length)))
    return sortSectionLayout([...dividers, ...body], schema.widgets, schema.sections)
  }, [schema.layouts, schema.widgets, schema.sections, kpiStripIds, emptiedSectionDividers, widgetMap])

  // Build react-grid-layout items from schema.layouts.
  // Layout entries whose widgetId starts with "__section_" are static dividers.
  const gridItems = useMemo<WidgetLayout[]>(() =>
    sortedLayouts.map((l) => {
      const isSection = l.widgetId.startsWith('__')
      return {
        i: l.widgetId,
        x: l.x,
        y: l.y,
        w: l.w,
        h: l.h,
        minW: isSection ? undefined : l.minW,
        minH: isSection ? undefined : l.minH,
        static: isSection,
        isDraggable: !isSection && editMode && !readOnly,
        isResizable: !isSection && editMode && !readOnly,
      }
    }),
  [sortedLayouts, readOnly, editMode])

  // Cognition density → grid spacing. Spacious snapshots breathe; compact strategy
  // decks pack tighter. Falls back to the standard grid for legacy schemas.
  // A user-chosen visual mode (executive/cinematic/operational) further scales density.
  const visualMode = useDashboardControls((s) => s.visualMode)
  const densityBoost = useDashboardControls((s) => s.densityBoost)
  const modeDef = getDashboardVisualMode(visualMode)
  // Consistency floors — even at the densest mode + lowest density trim, widgets keep
  // a usable row height and a minimum gutter so the grid never collapses unreadably.
  const rowHeight = Math.max(46, Math.round((schema.gridRowHeight ?? 80) * modeDef.rowHeightScale * densityBoost))
  const margin = Math.max(6, Math.round((schema.gridMargin ?? 14) * modeDef.marginScale * densityBoost))

  return (
    <div className="w-full">
      {/* Governance gate — quarantine banner when the package failed the consistency gate. */}
      {!editMode && <GovernanceNotice schema={schema as unknown as { quarantined?: boolean }} className="mb-3" />}
      {/* Phase 30 — cross-surface forecast consistency badge (one forecast/narrative per metric). */}
      {!editMode && schema.analyticsConsistency && (
        <ConsistencyBadge report={schema.analyticsConsistency} />
      )}
      {/* Phase 45 — the canonical executive thesis; the dashboard leads on "what is happening",
          then the KPI strip below is the evidence. Same thesis as the memo & deck. */}
      {!editMode && (schema as unknown as { storyThesis?: StoryThesis }).storyThesis && (
        <div className="mb-4">
          <ThesisBanner thesis={(schema as unknown as { storyThesis?: StoryThesis }).storyThesis} />
        </div>
      )}
      {/* DS V4 — KPI anchor with reading hierarchy: the ranked #1 metric leads (large, with
          sparkline) and the rest are compact supporting stat-lines beside it. Not a row of
          identical hero cards. View mode only; the metrics are pre-ranked (headline first). */}
      {kpiStripWidgets.length > 0 && <KpiAnchor widgets={kpiStripWidgets as KpiWidgetSchema[]} />}
      {/* Decision panel sits BELOW the metric anchor (numbers first, then the recommendation it
          supports). Edit mode hides it so the editor operates on the widget grid only. */}
      {!editMode && <DecisionLayerPanel decision={schema.decisionLayer} />}
      <GridLayout
        items={gridItems}
        isDraggable={editMode && !readOnly}
        isResizable={editMode && !readOnly}
        rowHeight={rowHeight}
        margin={margin}
        onLayoutChange={editMode ? (ls) => onLayoutChange?.(ls.map((l) => ({ i: l.i, x: l.x, y: l.y, w: l.w, h: l.h }))) : undefined}
      >
        {sortedLayouts.map((l) => {
          // Section divider — static grid item, non-interactive
          if (l.widgetId.startsWith('__section_')) {
            const sectionId = l.widgetId.slice('__section_'.length)
            const section = sectionMap.get(sectionId)
            return (
              <div key={l.widgetId} className="flex items-end w-full h-full pb-1.5">
                <SectionDivider
                  title={section?.title ?? sectionId}
                  description={section?.description}
                />
              </div>
            )
          }

          const widget = widgetMap.get(l.widgetId)
          if (!widget) return <div key={l.widgetId} />

          const selected = editMode && selectedId === l.widgetId
          return (
            <div
              key={l.widgetId}
              className="h-full"
              onClickCapture={editMode ? (e) => { e.stopPropagation(); onSelectWidget?.(l.widgetId) } : undefined}
              style={editMode ? {
                position: 'relative', borderRadius: 14, cursor: 'pointer',
                outline: selected ? '2px solid #8b5cf6' : '2px solid transparent',
                outlineOffset: 2, transition: 'outline-color 0.12s',
              } : undefined}
            >
              <WidgetRenderer
                widget={widget}
                animationIndex={widgetIndexMap.get(l.widgetId) ?? 0}
                onCrossfilter={editMode ? undefined : onCrossfilter}
                activeSelections={activeSelections}
                drillPaths={schema.drillPaths}
              />
            </div>
          )
        })}
      </GridLayout>
    </div>
  )
}

// ── Phase 30 — analytics consistency badge ──────────────────────────────────────

function ConsistencyBadge({ report }: { report: AnalyticsConsistencySchema }) {
  const ok = report.passed
  const pct = Math.round((report.consistency_score ?? 0) * 100)
  return (
    <div className="mb-3 inline-flex items-center gap-2 rounded-full border px-3 py-1 text-[11px]"
      style={{
        borderColor: ok ? 'rgba(16,185,129,0.4)' : 'rgba(239,68,68,0.4)',
        background: ok ? 'rgba(16,185,129,0.08)' : 'rgba(239,68,68,0.08)',
        color: ok ? '#10b981' : '#ef4444',
      }}
      title={`Forecast source: ${report.forecast_source} · ${report.checks} checks across ${report.surfaces_checked.join(', ')}`}>
      <span className="w-1.5 h-1.5 rounded-full" style={{ background: 'currentColor' }} />
      {ok
        ? `Analytics consistent — one forecast per metric (${pct}%)`
        : `Consistency ${pct}% — ${report.mismatches.length} mismatch${report.mismatches.length === 1 ? '' : 'es'}`}
    </div>
  )
}

// ── KPI anchor (DS V4 reading hierarchy) ────────────────────────────────────────
// The ranked #1 metric dominates (large lead card with sparkline); the remaining metrics
// are compact supporting stat-lines beside it. Replaces the row of identical hero cards so
// the executive's eye has one focal point, then the support. Degrades gracefully: a single
// KPI renders as a lone lead; with no support metrics there is no second column.

function KpiAnchor({ widgets }: { widgets: KpiWidgetSchema[] }) {
  const [lead, ...rest] = widgets
  const support = rest.slice(0, 5)

  if (support.length === 0) {
    return (
      <div className="mb-4 min-h-[120px]">
        <KPIWidget schema={lead} animationIndex={0} variant="lead" />
      </div>
    )
  }

  // The support grid wraps responsively (2–3 across) so 2 or 5 metrics both read cleanly,
  // and its rows stretch to match the lead card's height.
  return (
    <div
      className="mb-4 grid gap-3 items-stretch"
      style={{ gridTemplateColumns: 'minmax(0, 1.35fr) minmax(0, 2.4fr)' }}
    >
      <div className="min-h-[120px]">
        <KPIWidget schema={lead} animationIndex={0} variant="lead" />
      </div>
      <div
        className="grid gap-3"
        style={{
          gridTemplateColumns: `repeat(${Math.min(support.length, 3)}, minmax(0, 1fr))`,
          gridAutoRows: '1fr',
        }}
      >
        {support.map((w, i) => (
          <KPIWidget key={w.id} schema={w} animationIndex={i + 1} variant="strip" />
        ))}
      </div>
    </div>
  )
}

// ── Section divider ───────────────────────────────────────────────────────────

function SectionDivider({ title, description }: { title: string; description?: string }) {
  return (
    <div className="flex items-center gap-3 w-full">
      <div className="h-px flex-1 bg-border/40" />
      <span className="text-[12px] font-semibold text-foreground/70 tracking-[-0.005em] whitespace-nowrap">
        {title}
        {description && (
          <span className="font-normal normal-case tracking-normal text-muted-foreground/40 ml-2">
            — {description}
          </span>
        )}
      </span>
      <div className="h-px flex-1 bg-border/40" />
    </div>
  )
}

// ── Widget dispatcher ─────────────────────────────────────────────────────────
// Switch-case gives TypeScript full type narrowing — each component receives
// a correctly-typed schema prop with no casting required.

interface WidgetRendererProps {
  widget: WidgetSchema
  animationIndex: number
  onCrossfilter?: (dimension: string, value: string) => void
  activeSelections?: Record<string, string>
  drillPaths?: DrillPathSchema[]
}

function WidgetRenderer({ widget, animationIndex, onCrossfilter, activeSelections, drillPaths }: WidgetRendererProps) {
  switch (widget.type) {
    case 'kpi':
      return <KPIWidget schema={widget as KpiWidgetSchema} animationIndex={animationIndex} />
    case 'chart': {
      const chart = widget as ChartWidgetSchema
      const activeValue = chart.xAxis ? activeSelections?.[chart.xAxis] ?? null : null
      return (
        <ChartWidget
          schema={chart}
          animationIndex={animationIndex}
          onSelect={onCrossfilter}
          activeValue={activeValue}
          drillHint={drillHintForDimension(chart.xAxis, drillPaths)}
        />
      )
    }
    case 'table':
      return <TableWidget schema={widget as TableWidgetSchema} animationIndex={animationIndex} />
    case 'insight':
      return <InsightWidget schema={widget as InsightWidgetSchema} animationIndex={animationIndex} />
    case 'forecast':
      return <ForecastWidget schema={widget as ForecastWidgetSchema} animationIndex={animationIndex} />
    default:
      return <UnknownWidget type={(widget as WidgetSchema & { type: string }).type} />
  }
}

function UnknownWidget({ type }: { type: string }) {
  return (
    <div className="flex items-center justify-center h-full rounded-xl border border-dashed border-border text-xs text-muted-foreground">
      Unknown widget type: <code className="ml-1 font-mono">{type}</code>
    </div>
  )
}
