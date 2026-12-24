'use client'

import { useEffect, useState } from 'react'
import {
  LayoutDashboard, MonitorPlay, FileText, ExternalLink, Sparkles, Pencil,
  TrendingUp, TrendingDown, BarChart3, Layers, CheckCircle2, AlertCircle,
  LineChart, ArrowRight, Loader2,
} from 'lucide-react'
import { cn } from '@/shared/utilities/cn'
import { dashboardApi } from '@/shared/utilities/api'
import type { StudioSessionState, StudioArtifact, RecommendationPanelData } from '@/shared/utilities/connectors'
import type { DashboardSchema, KpiWidgetSchema } from '@/shared/schema_types/dashboard'
import { RecommendationPanel } from './RecommendationPanel'

const KIND_ICON: Record<string, React.ElementType> = {
  dashboard: LayoutDashboard, presentation: MonitorPlay, memo: FileText,
}

export function StudioCanvas({ session, onSwitch, recommendations, recommendationsLoading }: {
  session: StudioSessionState; onSwitch: (text: string) => void
  recommendations: RecommendationPanelData | null; recommendationsLoading: boolean
}) {
  const active: StudioArtifact | undefined =
    session.artifacts.find((a) => a.id === session.active_artifact_id) ??
    session.artifacts[session.artifacts.length - 1]

  if (!active) {
    // Before the first turn, show the Smart KPI Recommendation Panel instead of waiting for
    // a prompt — the platform already knows enough about this source to suggest where to
    // start. After that (e.g. every artifact undone), fall back to the plain empty state.
    if (session.turns.length === 0) {
      return <RecommendationPanel data={recommendations} loading={recommendationsLoading} onSend={onSwitch} />
    }
    return (
      <div className="flex-1 grid place-items-center bg-background/40">
        <div className="text-center px-8">
          <div className="w-12 h-12 rounded-2xl mx-auto mb-3 grid place-items-center bg-card/60 border border-border">
            <Sparkles size={20} className="text-primary" />
          </div>
          <p className="text-[14px] font-medium text-foreground">Your canvas is empty</p>
          <p className="text-[12px] text-muted-foreground mt-1 max-w-xs">
            Describe what you want in the chat and it&apos;ll appear here &mdash; live, editable, grounded in your data.
          </p>
        </div>
      </div>
    )
  }

  const editCount = session.edit_counts?.[active.id] ?? 0

  return (
    <div className="flex-1 flex flex-col min-w-0 bg-background/40">
      {/* artifact tab bar */}
      <div className="flex items-center gap-1.5 px-4 h-12 border-b border-border shrink-0">
        {session.artifacts.map((a) => {
          const Icon = KIND_ICON[a.kind] ?? LayoutDashboard
          const isActive = a.id === active.id
          const edits = session.edit_counts?.[a.id] ?? 0
          return (
            <button key={a.id}
              onClick={() => { if (!isActive) onSwitch(`show me the ${a.kind}`) }}
              className={cn('group inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[12.5px] transition-colors',
                isActive ? 'bg-primary/10 text-foreground border border-primary/20'
                         : 'text-muted-foreground hover:text-foreground hover:bg-muted/30 border border-transparent')}>
              <Icon size={13} className={isActive ? 'text-primary' : ''} />
              <span className="capitalize">{a.kind}</span>
              {edits > 0 && (
                <span className="inline-flex items-center gap-0.5 text-[9.5px] text-muted-foreground/70">
                  <Pencil size={8} /> {edits}
                </span>
              )}
            </button>
          )
        })}
        <a href={active.route} target="_blank" rel="noreferrer"
           className="ml-auto inline-flex items-center gap-1.5 text-[12px] text-muted-foreground hover:text-primary transition-colors px-2.5 py-1.5 rounded-lg border border-border hover:border-primary/30">
          Open <ExternalLink size={12} />
        </a>
      </div>

      {/* canvas body */}
      <div className="flex-1 min-h-0 relative overflow-auto">
        {active.kind === 'dashboard'
          ? <DashboardSnapshot artifact={active} editCount={editCount} />
          : <IframePreview artifact={active} editCount={editCount} />}
      </div>
    </div>
  )
}

// ── Dashboard snapshot (Slice 4) ──────────────────────────────────────────────
// Replaces the heavy iframe for dashboard artifacts. One API call fetches the
// schema; we surface headline KPI, growth, sections, widgets, forecast and
// quality — the executive view of what was generated.

function DashboardSnapshot({ artifact, editCount }: { artifact: StudioArtifact; editCount: number }) {
  const [schema, setSchema] = useState<DashboardSchema | null>(null)
  const [loading, setLoading] = useState(true)

  // Extract dashboard id from the artifact route (/dashboard/{id})
  const dashId = artifact.route.split('/dashboard/')[1]?.split('?')[0] ?? ''

  useEffect(() => {
    if (!dashId) return
    setLoading(true)
    dashboardApi.get(dashId)
      .then((r) => setSchema(r.data))
      .catch(() => setSchema(null))
      .finally(() => setLoading(false))
  }, [dashId, editCount])  // re-fetch after each edit

  if (loading) {
    return (
      <div className="flex-1 h-full grid place-items-center">
        <Loader2 size={20} className="animate-spin text-primary/60" />
      </div>
    )
  }

  if (!schema) {
    return <IframePreview artifact={artifact} editCount={editCount} />
  }

  // Extract headline KPI (first kpi widget in kpi_overview section)
  const kpiWidget = schema.widgets.find(
    (w): w is KpiWidgetSchema => w.type === 'kpi' && w.section === 'kpi_overview',
  )
  const headlineValue = kpiWidget?.computedData?.value
  const headlineChange = kpiWidget?.computedData?.changePercent
  const headlineLabel = kpiWidget?.metric ?? kpiWidget?.title ?? 'Revenue'
  const headlineFormat = kpiWidget?.format ?? 'number'

  const hasForecast = (schema.forecast?.length ?? 0) > 0 ||
    schema.widgets.some((w) => w.type === 'forecast')
  const sectionCount = schema.sections?.length ?? 0
  const widgetCount = schema.widgets.filter((w) => w.type !== 'insight').length
  const quality = schema.quality?.overall

  const formatVal = (v: number, fmt: string) => {
    if (fmt === 'currency') {
      if (v >= 1e9) return `$${(v / 1e9).toFixed(1)}B`
      if (v >= 1e6) return `$${(v / 1e6).toFixed(1)}M`
      if (v >= 1e3) return `$${(v / 1e3).toFixed(0)}K`
      return `$${v.toLocaleString()}`
    }
    if (fmt === 'percent') return `${v.toFixed(1)}%`
    if (v >= 1e9) return `${(v / 1e9).toFixed(1)}B`
    if (v >= 1e6) return `${(v / 1e6).toFixed(1)}M`
    if (v >= 1e3) return `${(v / 1e3).toFixed(0)}K`
    return v.toLocaleString()
  }

  const growthPositive = headlineChange != null && headlineChange >= 0

  return (
    <div className="h-full flex flex-col items-center justify-center px-8 py-10">
      <div className="w-full max-w-[520px] flex flex-col gap-5">

        {/* header */}
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-xl grid place-items-center shrink-0"
               style={{ background: 'hsl(var(--primary))' }}>
            <LayoutDashboard size={14} className="text-white" />
          </div>
          <div className="min-w-0">
            <div className="text-[13.5px] font-semibold text-foreground truncate">{schema.title}</div>
            <div className="text-[11px] text-muted-foreground">{schema.description}</div>
          </div>
        </div>

        {/* headline KPI card */}
        {headlineValue != null && (
          <div className="rounded-xl border border-border bg-card/60 p-5 flex items-center justify-between gap-4">
            <div>
              <div className="text-[11px] text-muted-foreground tracking-[-0.005em] mb-1">{headlineLabel}</div>
              <div className="text-[36px] font-semibold text-foreground tracking-tight leading-none tabular-nums" style={{ fontFamily: 'var(--font-mono)', letterSpacing: '-0.01em' }}>
                {formatVal(headlineValue, headlineFormat)}
              </div>
              {headlineChange != null && (
                <div className={cn('flex items-center gap-1 text-[12px] font-medium mt-1.5 tabular-nums',
                  growthPositive ? 'text-emerald-400' : 'text-red-400')}>
                  {growthPositive ? <TrendingUp size={13} /> : <TrendingDown size={13} />}
                  {headlineChange > 0 ? '+' : ''}{headlineChange.toFixed(1)}%
                  {kpiWidget?.comparison?.label && (
                    <span className="text-muted-foreground/60 font-normal ml-0.5 text-[11px]">
                      {kpiWidget.comparison.label}
                    </span>
                  )}
                </div>
              )}
            </div>
            <div className="w-14 h-14 rounded-xl bg-primary/10 border border-primary/15 grid place-items-center shrink-0">
              <BarChart3 size={26} className="text-primary/80" />
            </div>
          </div>
        )}

        {/* stats row */}
        <div className="grid grid-cols-3 gap-3">
          <StatChip icon={Layers} label="Sections" value={String(sectionCount)} />
          <StatChip icon={BarChart3} label="Widgets" value={String(widgetCount)} />
          <StatChip
            icon={hasForecast ? LineChart : AlertCircle}
            label="Forecast"
            value={hasForecast ? 'Included' : 'None'}
            accent={hasForecast}
          />
        </div>

        {/* quality bar */}
        {quality != null && (
          <div className="rounded-xl border border-border bg-card/40 px-4 py-3">
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
                <CheckCircle2 size={12} className="text-emerald-400" /> Quality Score
              </div>
              <span className="text-[12px] font-semibold text-foreground">{Math.round(quality * 100)}%</span>
            </div>
            <div className="h-1.5 rounded-full bg-muted/40 overflow-hidden">
              <div
                className="h-full rounded-full transition-[width] duration-300 ease-out"
                style={{
                  width: `${Math.round(quality * 100)}%`,
                  // Aurora: quality tier is meaning, but a solid fill — no gradient.
                  background: quality >= 0.8 ? '#15803D' : quality >= 0.6 ? '#B45309' : '#B42318',
                }}
              />
            </div>
            {schema.quality?.strengths?.slice(0, 2).map((s) => (
              <div key={s} className="text-[10.5px] text-muted-foreground/70 mt-1.5 leading-snug">{s}</div>
            ))}
          </div>
        )}

        {/* open button */}
        <a
          href={artifact.route}
          target="_blank"
          rel="noreferrer"
          className="w-full flex items-center justify-center gap-2 py-3 rounded-lg text-[13.5px] font-semibold text-white transition-[transform,filter] hover:brightness-110 active:scale-[0.98]"
          style={{ background: 'hsl(var(--primary))' }}
        >
          Open Dashboard <ArrowRight size={15} />
        </a>

        <p className="text-center text-[11px] text-muted-foreground/60">
          Keep refining in the chat &mdash; changes regenerate the full dashboard.
        </p>
      </div>
    </div>
  )
}

function StatChip({ icon: Icon, label, value, accent }: {
  icon: React.ElementType; label: string; value: string; accent?: boolean
}) {
  return (
    <div className="rounded-xl border border-border bg-card/40 px-3 py-2.5 flex flex-col gap-1">
      <div className="flex items-center gap-1 text-[10.5px] text-muted-foreground tracking-[-0.005em]">
        <Icon size={10} className={accent ? 'text-primary' : ''} /> {label}
      </div>
      <div className={cn('text-[13px] font-semibold', accent ? 'text-primary' : 'text-foreground')}>
        {value}
      </div>
    </div>
  )
}

// ── Iframe fallback (presentations, memos, or when schema fetch fails) ────────

function IframePreview({ artifact, editCount }: { artifact: StudioArtifact; editCount: number }) {
  return (
    <iframe
      key={`${artifact.id}-${editCount}`}
      src={`${artifact.route}?embed=1`}
      className="absolute inset-0 w-full h-full border-0 bg-background"
      title={artifact.title}
    />
  )
}
