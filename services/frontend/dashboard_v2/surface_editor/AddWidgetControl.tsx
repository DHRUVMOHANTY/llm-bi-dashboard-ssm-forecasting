'use client'

// ── Dashboard Surface Editor · Smart KPI & Chart Picker (UX Sprint) ────────────────
//
// Previously a blind free-text box requiring users to already know the dataset's
// measures and the supported chart shapes. Now a searchable, badge-labelled,
// multi-select KPI dropdown + chart-type dropdown, backed by the read-only
// GET /api/dashboard/{id}/picker discovery endpoint (Semantic Registry-classified)
// and a fixed 14-entry chart catalog. Adding still goes through the SAME, unmodified
// insert-kpi / insert-chart endpoints — this sprint changes discoverability only, not
// dashboard generation or how a widget gets computed.

import { useEffect, useMemo, useState } from 'react'
import { Sparkles, Loader2, Check, Hash, BarChart3 } from 'lucide-react'
import { dashboardApi, type PickerKpi, type PickerOptions } from '@/shared/utilities/api'
import { EDIT_BORDER_ACTIVE, EDIT_ACCENT_BG_STRONG } from '@/shared/design_editor/editorTokens'
import { useDashboardEditor } from './dashboardEditorStore'
import { CHART_CATALOG, badgeFor, suggestedCharts } from './chartCatalog'
import { SearchableMultiSelect, type MultiSelectItem } from './SearchableMultiSelect'

type Kind = 'kpi' | 'chart'

const SEMANTIC_LABEL: Record<PickerKpi['semanticType'], string> = {
  currency: 'Currency', percentage: 'Percentage', ratio: 'Ratio', count: 'Count',
  index: 'Index', duration: 'Duration', boolean: 'Boolean', score: 'Score',
  forecast_only: 'Forecast', unknown: '',
}

export function AddWidgetControl({ dashId }: { dashId: string }) {
  const addWidget = useDashboardEditor((s) => s.addWidget)
  const [open, setOpen] = useState(false)
  const [kind, setKind] = useState<Kind>('kpi')
  const [options, setOptions] = useState<PickerOptions | null>(null)
  const [optionsLoading, setOptionsLoading] = useState(false)
  const [selectedKpis, setSelectedKpis] = useState<string[]>([])
  const [selectedCharts, setSelectedCharts] = useState<string[]>([])
  const [loading, setLoading] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState(false)

  useEffect(() => {
    if (!open || options || optionsLoading) return
    setOptionsLoading(true)
    dashboardApi.pickerOptions(dashId)
      .then((res) => setOptions(res.data))
      .catch(() => setOptions({ kpis: [], hasTimeDimension: false, hasCategoricalDimension: false, kpiCount: 0 }))
      .finally(() => setOptionsLoading(false))
  }, [open, options, optionsLoading, dashId])

  const kpiByName = useMemo(() => new Map((options?.kpis ?? []).map((k) => [k.name, k])), [options])

  const kpiItems: MultiSelectItem[] = useMemo(
    () => (options?.kpis ?? []).map((k) => ({
      key: k.name,
      label: k.name,
      badge: badgeFor(k.semanticType),
      sublabel: SEMANTIC_LABEL[k.semanticType],
      searchText: k.aliases.join(' '),
    })),
    [options],
  )

  const primaryKpi: PickerKpi | undefined = kpiByName.get(selectedKpis[0] ?? '') ?? options?.kpis[0]

  const chartItems: MultiSelectItem[] = useMemo(
    () => CHART_CATALOG.map((c) => ({ key: c.type, label: c.label, badge: c.icon })),
    [],
  )
  const suggested = useMemo(
    () => suggestedCharts(primaryKpi, !!options?.hasTimeDimension, !!options?.hasCategoricalDimension),
    [primaryKpi, options],
  )

  const run = async () => {
    if (loading) return
    if (kind === 'kpi' && selectedKpis.length === 0) return
    if (kind === 'chart' && selectedCharts.length === 0) return
    setLoading(true); setMsg(null); setErr(false)
    let added = 0
    try {
      if (kind === 'kpi') {
        for (const name of selectedKpis) {
          const res = await dashboardApi.insertKpi(dashId, name, name)
          addWidget(dashId, res.data.widget as any, res.data.layout)
          added += 1
        }
        setMsg(`Added ${added} KPI${added === 1 ? '' : 's'}`)
        setSelectedKpis([])
      } else {
        const measureName = primaryKpi?.name ?? ''
        for (const type of selectedCharts) {
          const entry = CHART_CATALOG.find((c) => c.type === type)
          const query = [measureName, entry?.queryHint].filter(Boolean).join(' ').trim() || measureName
          const res = await dashboardApi.insertChart(dashId, query, { kpiName: measureName, chartType: type })
          addWidget(dashId, res.data.widget as any, res.data.layout)
          added += 1
        }
        setMsg(`Added ${added} chart${added === 1 ? '' : 's'}`)
        setSelectedCharts([])
      }
      setTimeout(() => setMsg(null), 2800)
    } catch {
      setErr(true)
      setMsg(added > 0 ? `Added ${added}, then hit an error.` : `Couldn’t add that — try a different pick.`)
    } finally {
      setLoading(false)
    }
  }

  if (!open) {
    return (
      <button
        onClick={() => setOpen(true)}
        style={{ display: 'flex', alignItems: 'center', gap: 5, height: 24, padding: '0 9px', borderRadius: 7, cursor: 'pointer', border: '1px solid rgba(139,92,246,0.4)', background: 'rgba(139,92,246,0.12)', color: '#c9bdf5', fontSize: 11, fontWeight: 600 }}
      >
        <Sparkles size={11} /> Add widget
      </button>
    )
  }

  const tab = (k: Kind, label: string, Icon: typeof Hash) => (
    <button
      key={k}
      onClick={() => { setKind(k); setMsg(null); setErr(false) }}
      style={{
        display: 'flex', alignItems: 'center', gap: 4, height: 24, padding: '0 8px', borderRadius: 6, cursor: 'pointer', fontSize: 11, fontWeight: 600,
        border: kind === k ? EDIT_BORDER_ACTIVE : '1px solid #2c2f38',
        background: kind === k ? EDIT_ACCENT_BG_STRONG : 'transparent',
        color: kind === k ? '#c9bdf5' : '#8b8f99',
      }}
    >
      <Icon size={11} /> {label}
    </button>
  )

  const canAdd = kind === 'kpi' ? selectedKpis.length > 0 : selectedCharts.length > 0

  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: 8 }} onClick={(e) => e.stopPropagation()}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <div style={{ display: 'flex', gap: 4 }}>
            {tab('kpi', 'KPI', Hash)}
            {tab('chart', 'Chart', BarChart3)}
          </div>
          <span style={{ fontSize: 10, color: '#6b7280' }}>
            {optionsLoading
              ? 'Loading…'
              : `Available — ${options?.kpiCount ?? 0} KPIs · ${CHART_CATALOG.length} Chart Types`}
          </span>
        </div>

        {kind === 'kpi' ? (
          <SearchableMultiSelect
            items={kpiItems}
            selected={selectedKpis}
            onChange={setSelectedKpis}
            placeholder='Search KPIs — try "salary", "people", "quit"…'
            emptyText="No KPIs discovered for this dataset yet."
            helperText="Select one or more KPIs."
          />
        ) : (
          <SearchableMultiSelect
            items={chartItems}
            selected={selectedCharts}
            onChange={setSelectedCharts}
            suggestedKeys={suggested as string[]}
            placeholder="Search chart types…"
            emptyText="No chart types available."
            helperText="Choose a visualization."
          />
        )}
      </div>

      <button
        onClick={run}
        disabled={loading || !canAdd}
        style={{ display: 'flex', alignItems: 'center', gap: 4, height: 24, padding: '0 10px', borderRadius: 7, cursor: loading || !canAdd ? 'default' : 'pointer', border: EDIT_BORDER_ACTIVE, background: canAdd ? EDIT_ACCENT_BG_STRONG : 'transparent', color: canAdd ? '#c9bdf5' : '#4b4f58', fontSize: 11, fontWeight: 600, opacity: loading ? 0.7 : 1 }}
      >
        {loading ? <Loader2 size={11} className="animate-spin" /> : 'Add'}
      </button>
      {msg && (
        <span style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 11, color: err ? '#f87171' : '#34d399', whiteSpace: 'nowrap' }}>
          {!err && <Check size={11} />} {msg}
        </span>
      )}
      <button onClick={() => setOpen(false)} style={{ background: 'none', border: 'none', color: '#6b7280', cursor: 'pointer', fontSize: 11 }}>done</button>
    </div>
  )
}
