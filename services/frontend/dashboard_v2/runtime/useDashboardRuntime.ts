'use client'

import { useEffect, useMemo, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { dashboardApi } from '@/shared/utilities/api'
import type { DashboardSchema } from '@/shared/schema_types/dashboard'
import { useInteractionStore } from './interactionStore'

/**
 * The reactive bridge: subscribes to the interaction store, debounces, calls the
 * recompute endpoint, and returns a schema whose widgets carry the FILTERED data.
 *
 * This is the single recompute path — FilterBar changes and chart cross-filters both
 * arrive here through the store, so there is no duplicated wiring.
 */
export function useDashboardRuntime(id: string, schema: DashboardSchema | undefined) {
  const filters = useInteractionStore((s) => s.filters)
  const cognitionMode = useInteractionStore((s) => s.cognitionMode)
  const archetypeOverride = useInteractionStore((s) => s.archetypeOverride)
  const clear = useInteractionStore((s) => s.clear)

  // Reset interaction state when navigating to a different dashboard.
  useEffect(() => {
    clear()
  }, [id, clear])

  // Invalidation counter — how many recomputes this view has triggered (dev health).
  const [recomputeCount, setRecomputeCount] = useState(0)

  const { mutate, data, isPending, isError, reset } = useMutation({
    mutationFn: (payload: { filters: Record<string, unknown>; cognitionMode?: string | null; archetypeOverride?: string | null }) =>
      dashboardApi.query(id, payload).then((r) => r.data),
    onSuccess: () => setRecomputeCount((c) => c + 1),
    onError: (err) => {
      // Previously silent: a failed recompute left `data` untouched and the UI just kept
      // showing the unfiltered view with no indication anything went wrong. Surface it so
      // "filters aren't doing anything" is visibly a real error, not a UI illusion.
      // eslint-disable-next-line no-console
      console.error(`Dashboard filter recompute failed for ${id}:`, err)
    },
  })

  // Any active interaction — filters OR a conversational cognition/archetype override.
  const active = Object.keys(filters).length > 0 || Boolean(cognitionMode) || Boolean(archetypeOverride)

  // Debounce: collapse rapid filter / cross-filter / intent changes into one recompute.
  useEffect(() => {
    if (!active) {
      reset()
      return
    }
    const t = setTimeout(() => mutate({ filters, cognitionMode, archetypeOverride }), 250)
    return () => clearTimeout(t)
  }, [filters, cognitionMode, archetypeOverride, active, mutate, reset])

  const renderedSchema = useMemo<DashboardSchema | undefined>(() => {
    if (!schema) return undefined
    const wd = data?.widgetData
    const narrative = data?.narrative
    if (!wd && !narrative) return schema

    // Runtime insight re-texting: map ranked filtered insights onto the existing
    // insight widgets in DOM order, so the cards reactively reflect the filtered view.
    const insightByWid: Record<string, { text: string; severity?: string; tags?: string[] }> = {}
    if (narrative?.insights?.length) {
      const insightWidgets = schema.widgets.filter((w) => w.type === 'insight')
      insightWidgets.forEach((w, i) => {
        const ins = narrative.insights[i]
        if (ins) insightByWid[w.id] = { text: ins.text, severity: ins.severity, tags: ins.tags }
      })
    }

    return {
      ...schema,
      widgets: schema.widgets.map((w) => {
        if (insightByWid[w.id]) {
          const ins = insightByWid[w.id]
          return { ...w, text: ins.text, severity: ins.severity ?? (w as { severity?: string }).severity, tags: ins.tags }
        }
        if (wd?.[w.id]) return { ...w, computedData: wd[w.id] }
        return w
      }) as DashboardSchema['widgets'],
    }
  }, [schema, data])

  return {
    renderedSchema,
    narrative: data?.narrative,
    loading: isPending,
    filterError: isError,
    rowCount: data?.rowCount,
    totalRows: data?.totalRows,
    active,
    timings: data?.timings,
    recomputeCount,
  }
}
