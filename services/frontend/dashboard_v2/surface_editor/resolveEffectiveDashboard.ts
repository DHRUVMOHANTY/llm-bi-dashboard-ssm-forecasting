// ── Dashboard Surface Editor · Effective resolver ─────────────────────────────────
//
// Composes (generated dashboard + editor overrides) → effective schema. Single seam
// through which edits reach rendering; widgets/runtime never read overrides directly.

import type { DashboardSchema } from '@/shared/schema_types/dashboard'
import type { DashEdits, WidgetPatch } from './dashboardEditorStore'

/** Apply a per-widget patch (chart-type swap + text field overrides). Used for both
 *  generated and user-inserted widgets so an added chart is just as editable. */
function applyPatch(widget: any, p: WidgetPatch | undefined): any {
  if (!p) return widget
  const out: any = { ...widget }
  if (p.chartType !== undefined && out.type === 'chart') out.chartType = p.chartType
  if (p.fields) for (const [k, v] of Object.entries(p.fields)) out[k] = v
  return out
}

export function resolveEffectiveDashboard(
  schema: DashboardSchema,
  edits: DashEdits | undefined,
): DashboardSchema {
  if (!edits) return schema
  const removed = new Set(edits.removed)

  const widgets = schema.widgets
    .filter((w) => !removed.has(w.id))
    .map((w) => applyPatch(w, edits.patches[w.id]))

  const layouts = schema.layouts
    .filter((l) => !removed.has(l.widgetId))
    .map((l) => {
      const box = edits.layouts[l.widgetId]
      return box ? { ...l, ...box } : l
    })

  // Append user-inserted (semantically-detected) widgets at the bottom of the grid.
  // Patches apply here too, so an inserted chart's type/title is editable like any other.
  const added = edits.added ?? {}
  let y = layouts.reduce((m, l) => Math.max(m, l.y + l.h), 0)
  for (const { widget, layout } of Object.values(added)) {
    widgets.push(applyPatch(widget, edits.patches[widget.id]))
    const box = edits.layouts[widget.id]   // user may have moved/resized the added widget
    layouts.push({
      widgetId: widget.id,
      x: box?.x ?? 0,
      y: box?.y ?? y,
      w: box?.w ?? layout.w,
      h: box?.h ?? layout.h,
      minW: layout.minW,
      minH: layout.minH,
    } as any)
    y += layout.h
  }

  return { ...schema, widgets, layouts }
}
