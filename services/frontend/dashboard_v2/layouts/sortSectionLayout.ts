// Canonical section ordering (Phase 23 Slice 3 — KPI-First Layout).
// Enforces the display order: Exec Summary → KPI Overview → Forecast → Theme Sections →
// Advanced Insights, regardless of what y-coordinates the backend assigned.
// Safe for all dashboard ages — old schemas without sections fall through unchanged.

import type { LayoutSchema, SectionSchema, WidgetSchema } from '@/shared/schema_types/dashboard'

// Lower number = higher on the page.
// DS v2 hierarchy: the KPI row is the metric anchor and leads the grid; the executive
// briefing follows it (numbers first, then the narrative that interprets them).
const PRIORITY: Record<string, number> = {
  kpi_overview: 0,
  executive_summary: 1,
  forecast_outlook: 2,
  forecast: 2,
}

const FOOTER_SECTIONS = new Set([
  'insights', 'recommendations', 'advanced_insights', 'drill', 'drill_paths',
])

function sectionPriority(id: string): number {
  if (PRIORITY[id] !== undefined) return PRIORITY[id]
  if (FOOTER_SECTIONS.has(id)) return 100
  return 10 // theme sections in between
}

/**
 * Re-orders layout items so sections appear in canonical priority order, and
 * compacts each section so no vertical gap remains — neither between a section
 * header and its first row, between rows, nor between sections.
 *
 * Rows are inferred from the incoming y-coordinates: items sharing a y belong
 * to the same visual row and are re-stacked consecutively by ascending y. This
 * makes the grid height exactly track its content, so no phantom whitespace is
 * reserved below the last widget. x / w / h are never changed.
 *
 * Layout entries assigned to a section are grouped by that section; a section
 * header (`__section_<id>`) always leads its group. Falls back to the original
 * array when no section information is present.
 */
export function sortSectionLayout(
  layouts: LayoutSchema[],
  widgets: WidgetSchema[],
  sections: SectionSchema[] | undefined,
): LayoutSchema[] {
  if (!sections || sections.length === 0) return layouts

  // Build widgetId → sectionId map from widget metadata.
  const widgetSection = new Map<string, string>()
  for (const w of widgets) {
    if (w.section) widgetSection.set(w.id, w.section)
  }

  const getSectionId = (l: LayoutSchema): string => {
    if (l.widgetId.startsWith('__section_')) {
      return l.widgetId.slice('__section_'.length)
    }
    return widgetSection.get(l.widgetId) ?? '__unknown__'
  }

  // Group layout items by section.
  const groups = new Map<string, LayoutSchema[]>()
  for (const l of layouts) {
    const sid = getSectionId(l)
    const bucket = groups.get(sid)
    if (bucket) bucket.push(l)
    else groups.set(sid, [l])
  }

  // Sort section ids by canonical priority (stable — same priority keeps original order).
  const sectionIds = [...groups.keys()].sort(
    (a, b) => sectionPriority(a) - sectionPriority(b),
  )

  // Reassign y values: pack sections vertically in the new order, and within each
  // section pack rows consecutively so every internal gap is squeezed out.
  const result: LayoutSchema[] = []
  let nextY = 0
  for (const sid of sectionIds) {
    const items = groups.get(sid)!
    const header = items.find((i) => i.widgetId.startsWith('__section_'))
    const body = items.filter((i) => !i.widgetId.startsWith('__section_'))

    if (header) {
      result.push({ ...header, y: nextY })
      nextY += header.h // headers are 1 row
    }

    // Bucket body items into rows by their original y (same y === same visual row),
    // then stack the rows with no vertical gaps between them.
    const rowKeys = [...new Set(body.map((i) => i.y))].sort((a, b) => a - b)
    for (const key of rowKeys) {
      const rowItems = body.filter((i) => i.y === key)
      const rowHeight = Math.max(...rowItems.map((i) => i.h))
      for (const item of rowItems) {
        result.push({ ...item, y: nextY })
      }
      nextY += rowHeight
    }
  }

  return result
}
