'use client'

// ── Communication Studio (Phase 19) ───────────────────────────────────────────────
// Intent-driven analytical communication. You describe the goal; a deterministic intent
// engine reads it, a planner maps it onto the cognition/narrative/theme knobs, and the
// existing pipeline generates the surface. The LLM only refines prose downstream.
// Premium dark — uses the app theme tokens so it's coherent with every other page.

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useRouter } from 'next/navigation'
import {
  Sparkles, Loader2, Wand2, Database, TrendingUp, BarChart3, Layers,
  ShieldAlert, LayoutTemplate, LineChart, ChevronRight, Plus,
} from 'lucide-react'
import {
  datasetsApi, studioApi,
  type StudioControls, type StudioPlanResult, type StudioGenerateResult, type SurfaceDesign,
} from '@/shared/utilities/api'
import type { Dataset } from '@/shared/schema_types'
import { usePresentationControls } from '@/presentation_engine_v2/design_editor/controlsStore'
import { useDashboardControls } from '@/dashboard_v2/design/dashboardControls'
import { IntentPreview } from './IntentPreview'
import { DesignPreview } from './DesignPreview'
import { SemanticControls } from './SemanticControls'
import { GeneratingOverlay } from './GeneratingOverlay'
import { ResultPanel } from './ResultPanel'
import { SuggestionRow } from './SuggestionRow'
import { VersionHistory } from './VersionHistory'
import { useGenerationMemory, type GenVersion } from './generationMemory'
import { EXAMPLES, type Refinement } from './constants'

const EXAMPLE_ICON = { growth: TrendingUp, risk: ShieldAlert, board: LayoutTemplate, analysis: LineChart }
// Aurora: one solid accent on chrome, never a gradient.
const GRAD = 'hsl(var(--primary))'

export function StudioView() {
  const router = useRouter()
  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [datasetId, setDatasetId] = useState<string | null>(null)
  const [prompt, setPrompt] = useState('')
  const [controls, setControls] = useState<StudioControls>({})
  const [planResult, setPlanResult] = useState<StudioPlanResult | null>(null)
  const [planning, setPlanning] = useState(false)
  const [generating, setGenerating] = useState(false)
  const [result, setResult] = useState<StudioGenerateResult | null>(null)
  const [currentVersionId, setCurrentVersionId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const recordVersion = useGenerationMemory((s) => s.record)

  useEffect(() => {
    datasetsApi.list().then((r) => {
      const ready = r.data.filter((d) => d.status === 'ready')
      setDatasets(ready)
      if (ready.length) setDatasetId((cur) => cur ?? ready[0].id)
    }).catch(() => setError('Could not load datasets.'))
  }, [])

  const planTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  useEffect(() => {
    if (!datasetId) return
    if (planTimer.current) clearTimeout(planTimer.current)
    planTimer.current = setTimeout(async () => {
      setPlanning(true); setError(null)
      try {
        const res = await studioApi.plan({ prompt, dataset_id: datasetId, controls })
        setPlanResult(res.data)
      } catch {
        setError('Planning failed — is the dataset still available?')
      } finally {
        setPlanning(false)
      }
    }, 300)
    return () => { if (planTimer.current) clearTimeout(planTimer.current) }
  }, [prompt, datasetId, controls])

  const onControl = useCallback((field: keyof StudioControls, value: string) => {
    setControls((c) => ({ ...c, [field]: value }))
  }, [])

  const runGenerate = async (over?: { prompt?: string; controls?: StudioControls }) => {
    if (!datasetId || generating) return
    const p = over?.prompt ?? prompt
    const c = over?.controls ?? controls
    setGenerating(true); setError(null)
    try {
      const res = await studioApi.generate({ prompt: p, dataset_id: datasetId, controls: c })
      setResult(res.data)
      const pl = res.data.plan
      const vid = recordVersion(datasetId, {
        prompt: p, controls: c, route: res.data.route,
        summary: {
          surface: pl.surface, audience: pl.audience, archetype: pl.archetype_override,
          density: pl.verbosity, theme: pl.theme, focusColumns: pl.focus_columns,
        },
      })
      setCurrentVersionId(vid)
    } catch {
      setError('Generation failed. Please try again.')
    } finally {
      setGenerating(false)
    }
  }

  const restoreVersion = (v: GenVersion) => {
    setPrompt(v.prompt); setControls(v.controls)
    runGenerate({ prompt: v.prompt, controls: v.controls })
  }

  const applyAdjustment = (patch: Record<string, string>, promptSuffix?: string | null) => {
    const nextControls = { ...controls, ...patch }
    const nextPrompt = promptSuffix ? prompt + promptSuffix : prompt
    setControls(nextControls)
    if (promptSuffix) setPrompt(nextPrompt)
    runGenerate({ prompt: nextPrompt, controls: nextControls })
  }
  const applyRefinement = (r: Refinement) => applyAdjustment(r.patch, r.promptSuffix)
  const startOver = () => { setResult(null) }

  const applyDesign = (d: SurfaceDesign) => {
    if (d.surface === 'memo') return
    if (d.surface === 'dashboard') {
      const c = useDashboardControls.getState()
      if (d.visual_mode) c.setVisualMode(d.visual_mode as never)
      c.setDensityBoost(d.density_boost); c.setStoryOverlays(d.story_overlays)
    } else {
      const c = usePresentationControls.getState()
      if (d.style_mode) c.setStyleMode(d.style_mode as never)
      c.setCinematicBoost(d.cinematic_boost); c.setStoryOverlays(d.story_overlays)
      c.setFontPreset(d.font_preset); c.setAccentGrade(d.accent_grade)
    }
  }
  const openResult = () => { if (!result) return; applyDesign(result.design); router.push(result.route) }

  const intent = planResult?.intent ?? null
  const plan = planResult?.plan ?? null
  const dsSummary = planResult?.dataset
  const activeDataset = useMemo(() => datasets.find((d) => d.id === datasetId), [datasets, datasetId])
  const surfaceLabel = { dashboard: 'Dashboard', memo: 'Memo', presentation: 'Presentation' }[plan?.surface ?? 'presentation'] ?? 'Presentation'
  const canGenerate = Boolean(datasetId) && !generating

  return (
    <div className="relative flex flex-1 min-h-0 overflow-hidden">
      {/* Ambient backdrop */}
      <div className="absolute inset-0 pointer-events-none z-0" aria-hidden style={{
        background:
          'radial-gradient(60% 42% at 50% -8%, rgba(99,102,241,0.16), transparent 60%),' +
          'radial-gradient(44% 38% at 92% 4%, rgba(34,211,238,0.10), transparent 60%)',
      }} />

      {/* ── LEFT · data context ─────────────────────────────────────────────── */}
      <aside className="relative z-10 w-[244px] shrink-0 border-r border-border bg-card/20 backdrop-blur-sm overflow-y-auto p-4 flex flex-col gap-5">
        <SectionLabel>Dataset</SectionLabel>
        <div className="space-y-1 -mt-2">
          {datasets.length === 0 && <p className="text-[11px] text-muted-foreground/70">No ready datasets. Upload one first.</p>}
          {datasets.map((d) => {
            const on = d.id === datasetId
            return (
              <button key={d.id} onClick={() => { setDatasetId(d.id); setPlanResult(null); setResult(null) }}
                className={`w-full flex items-center gap-2 px-2.5 py-2 rounded-xl text-left text-[12px] border transition-all ${
                  on ? 'border-primary/45 bg-primary/10 text-primary' : 'border-transparent text-muted-foreground hover:bg-muted/40 hover:text-foreground'}`}>
                <Database size={13} className="shrink-0" />
                <span className="truncate flex-1">{d.original_filename}</span>
                {on && <ChevronRight size={13} className="shrink-0 opacity-70" />}
              </button>
            )
          })}
        </div>

        {activeDataset && (
          <div className="grid grid-cols-2 gap-2">
            <Stat label="Rows" value={activeDataset.row_count?.toLocaleString?.() ?? '—'} />
            <Stat label="Cols" value={String(activeDataset.column_count ?? '—')} />
          </div>
        )}

        {dsSummary ? (
          <>
            <SummaryGroup icon={TrendingUp} label="Measures" items={dsSummary.measures} accent="#34d399" />
            <SummaryGroup icon={Layers} label="Dimensions" items={dsSummary.dimensions} accent="#60a5fa" />
            <div className={`flex items-center gap-2 text-[11px] px-2.5 py-2 rounded-lg border ${dsSummary.forecastReady ? 'border-emerald-500/30 bg-emerald-500/[0.06]' : 'border-border'}`}>
              <BarChart3 size={13} className={dsSummary.forecastReady ? 'text-emerald-400' : 'text-muted-foreground/50'} />
              <span className={dsSummary.forecastReady ? 'text-emerald-400' : 'text-muted-foreground/60'}>
                {dsSummary.forecastReady ? 'Forecast-ready' : 'Not forecast-ready'}
              </span>
            </div>
          </>
        ) : (
          <p className="text-[10.5px] text-muted-foreground/50 leading-relaxed">Measures, dimensions and forecast readiness appear here as the studio reads your data.</p>
        )}

        <div className="mt-auto pt-2">
          <VersionHistory datasetId={datasetId} currentId={currentVersionId} onRestore={restoreVersion} />
        </div>
      </aside>

      {/* ── CENTER · composer ───────────────────────────────────────────────── */}
      <main className="relative z-10 flex-1 min-w-0 overflow-y-auto">
        <div className="max-w-[680px] mx-auto px-6 py-14 flex flex-col gap-7">
          <div className="text-center">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-primary/25 bg-primary/[0.07] text-primary text-[11px] mb-4">
              <Sparkles size={12} /> Communication Studio
            </div>
            <h1 className="text-[30px] leading-[1.12] font-semibold text-foreground tracking-tight" style={{ fontFamily: 'Poppins, system-ui, sans-serif' }}>
              Direct an analytical<br />communication system.
            </h1>
            <p className="text-[13.5px] text-muted-foreground mt-2.5 max-w-[500px] mx-auto leading-relaxed">
              Describe the audience, story and focus. The studio plans cognition, narrative and design — then generates a real surface.
            </p>
          </div>

          {/* Prompt composer — calm by default, glows on focus */}
          <div className="rounded-2xl border border-border bg-card/60 backdrop-blur-xl p-4 transition-colors focus-within:border-primary/50">
            <div>
              <textarea value={prompt} onChange={(e) => setPrompt(e.target.value)} rows={3}
                placeholder="Describe the communication — e.g. an investor-ready growth presentation focused on profitability and APAC expansion."
                className="w-full bg-transparent resize-none outline-none text-[15px] text-foreground placeholder:text-muted-foreground/40 leading-relaxed" />
              <div className="flex items-center justify-between pt-3 border-t border-border/50 mt-1.5">
                <span className="text-[11px] text-muted-foreground flex items-center gap-2">
                  {planning && <Loader2 size={11} className="animate-spin" />}
                  <Dot c="hsl(var(--primary))" /> <span className="text-foreground/80 font-medium">{surfaceLabel}</span>
                  <Dot c="#818cf8" /> {cap(plan?.tone ?? intent?.tone ?? 'executive')}
                  <Dot c="#34d399" /> {cap(plan?.verbosity ?? 'medium')}
                </span>
                <button onClick={() => runGenerate()} disabled={!canGenerate}
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-2xl text-[13px] font-semibold text-white disabled:opacity-50 disabled:cursor-not-allowed transition-all hover:brightness-110 active:scale-[0.98]"
                  style={{ background: GRAD, boxShadow: '0 8px 24px rgba(99,102,241,0.3)' }}>
                  {generating && !result ? <Loader2 size={15} className="animate-spin" /> : <Wand2 size={15} />}
                  {result ? 'Regenerate' : `Generate ${surfaceLabel.toLowerCase()}`}
                </button>
              </div>
            </div>
          </div>

          {result && <ResultPanel result={result} generating={generating} onRefine={applyRefinement} onOpen={openResult} onReset={startOver} />}

          {!result && prompt.trim() && planResult?.suggestions && <SuggestionRow suggestions={planResult.suggestions} onApply={(s) => applyAdjustment(s.patch, s.prompt_suffix)} />}

          {error && <div className="text-[12px] text-red-400 bg-red-500/10 border border-red-500/25 rounded-xl px-3 py-2">{error}</div>}

          {!prompt && !result && (
            <div>
              <p className="text-[10.5px] font-semibold text-muted-foreground/55 uppercase tracking-widest mb-2.5 text-center">Try a starting point</p>
              <div className="grid grid-cols-2 gap-2.5">
                {EXAMPLES.map((ex) => {
                  const Icon = EXAMPLE_ICON[ex.icon]
                  return (
                    <button key={ex.text} onClick={() => setPrompt(ex.text)}
                      className="group text-left p-3.5 rounded-2xl border border-border bg-card/40 hover:bg-card/70 hover:border-primary/40 transition-all">
                      <div className="flex items-center gap-2 mb-1.5">
                        <span className="w-6 h-6 rounded-lg bg-primary/12 border border-primary/20 flex items-center justify-center">
                          <Icon size={13} className="text-primary" />
                        </span>
                        <span className="text-[10.5px] font-semibold text-muted-foreground uppercase tracking-wider">{ex.tag}</span>
                      </div>
                      <p className="text-[12px] text-foreground/80 leading-snug">{ex.text}</p>
                    </button>
                  )
                })}
              </div>
            </div>
          )}

          {!result && prompt.trim() && <IntentPreview intent={intent} plan={plan} loading={planning} />}
        </div>
      </main>

      {/* ── RIGHT · design + controls ───────────────────────────────────────── */}
      <aside className="relative z-10 w-[288px] shrink-0 border-l border-border bg-card/20 backdrop-blur-sm overflow-y-auto p-4">
        <SectionLabel>Design language</SectionLabel>
        <div className="mt-2"><DesignPreview design={planResult?.design ?? null} /></div>
        <div className="mt-7"><SemanticControls intent={intent} plan={plan} controls={controls} onControl={onControl} /></div>
      </aside>

      {generating && !result && <GeneratingOverlay plan={plan} />}
    </div>
  )
}

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)
function Dot({ c }: { c: string }) { return <span className="inline-block w-1.5 h-1.5 rounded-full" style={{ background: c }} /> }
function SectionLabel({ children }: { children: React.ReactNode }) {
  return <p className="text-[10px] font-semibold text-muted-foreground/60 uppercase tracking-widest">{children}</p>
}
function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-border bg-card/40 px-2.5 py-2">
      <div className="text-[9.5px] uppercase tracking-wider text-muted-foreground/55">{label}</div>
      <div className="text-[15px] font-semibold text-foreground/90 mt-0.5">{value}</div>
    </div>
  )
}
function SummaryGroup({ icon: Icon, label, items, accent }: { icon: React.ElementType; label: string; items: string[]; accent: string }) {
  if (!items?.length) return null
  return (
    <div>
      <div className="flex items-center gap-1.5 mb-1.5">
        <Icon size={12} style={{ color: accent }} />
        <span className="text-[10px] font-semibold text-muted-foreground/60 uppercase tracking-widest">{label}</span>
        <span className="text-[10px] text-muted-foreground/50 font-mono">{items.length}</span>
      </div>
      <div className="flex flex-wrap gap-1">
        {items.slice(0, 8).map((it) => (
          <span key={it} className="text-[10.5px] px-1.5 py-0.5 rounded bg-muted/40 text-muted-foreground truncate max-w-full">{it}</span>
        ))}
      </div>
    </div>
  )
}
