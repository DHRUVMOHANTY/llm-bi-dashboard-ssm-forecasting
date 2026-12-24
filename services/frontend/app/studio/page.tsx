'use client'

// AI Workspace — the rich compose screen (Phase 23). The Communication-Studio layout the
// user wanted (sources · prompt + starting points · semantic controls), now unified:
//   • sources combine SAVED DATASETS (CSV) and SAVED DATABASE connections,
//   • Generate opens the CONVERSATIONAL chat canvas (refine by talking),
//   • controls + prompt seed the first turn.
// It always works — your data is always here — and there's one front door.

import { useEffect, useMemo, useRef, useState, useCallback } from 'react'
import { useRouter } from 'next/navigation'
import {
  Sparkles, Database, Table2, Plug, Upload, Wand2, Loader2, ChevronRight, ChevronDown,
  LayoutDashboard, MonitorPlay, FileText, TrendingUp, ShieldAlert, LayoutTemplate, LineChart,
  Users, Package, Globe, Target, Plus, ExternalLink, MessageSquare, ArrowRight,
} from 'lucide-react'
import { datasetsApi } from '@/shared/utilities/api'
import type { StudioControls } from '@/shared/utilities/api'
import { studioApi, type StudioSessionSummary, type SessionArtifactRef, type ConnectionConfig, type RecommendationPanelData } from '@/shared/utilities/connectors'
import { savedConnections, type SavedConnection } from '@/shared/utilities/savedConnections'
import { rememberSession } from '@/shared/utilities/workspace'
import type { Dataset } from '@/shared/schema_types/dataset'
import { SemanticControls } from '@/communication_studio/SemanticControls'
import { BUSINESS_QUESTIONS, type BQIcon } from '@/communication_studio/constants'
import { SmartStartingPoints } from '@/communication_studio/SmartStartingPoints'
import { cn } from '@/shared/utilities/cn'

// Aurora: one solid accent, never a gradient on chrome.
const GRAD = 'hsl(var(--primary))'
const BQ_ICON: Record<BQIcon, React.ElementType> = {
  growth: TrendingUp, customer: Users, regional: Globe,
  product: Package, forecast: LineChart, risk: ShieldAlert, opportunity: Target,
}
type Source =
  | { kind: 'dataset'; key: string; label: string; sub: string; id: string }
  | { kind: 'connection'; key: string; label: string; sub: string; config: ConnectionConfig }

export default function WorkspaceCompose() {
  const router = useRouter()
  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [connections, setConnections] = useState<SavedConnection[]>([])
  const [sessions, setSessions] = useState<StudioSessionSummary[]>([])
  const [selectedKey, setSelectedKey] = useState<string | null>(null)
  const [prompt, setPrompt] = useState('')
  const [controls, setControls] = useState<StudioControls>({})
  const [generating, setGenerating] = useState(false)
  const [error, setError] = useState<string | null>(null)
  // Show compose form below the library, or inline when there are no sessions yet.
  const [showCompose, setShowCompose] = useState(false)
  // Smart KPI Recommendation Panel — fetched the moment a source is selected, before any
  // prompt is typed (mirrors the existing `warm` pre-fetch below).
  const [recommendations, setRecommendations] = useState<RecommendationPanelData | null>(null)
  const [recommendationsLoading, setRecommendationsLoading] = useState(false)

  useEffect(() => {
    setConnections(savedConnections.list())
    Promise.allSettled([datasetsApi.list(), studioApi.sessions()]).then(([d, s]) => {
      if (d.status === 'fulfilled') setDatasets(d.value.data.filter((x) => x.status === 'ready'))
      // Hide empty junk sessions (0 turns, nothing produced) — studio debris, not work to resume.
      if (s.status === 'fulfilled') setSessions(s.value.data.sessions.filter((x) => (x.turns ?? 0) > 0))
    })
  }, [])

  const sources = useMemo<Source[]>(() => [
    ...connections.map((c) => ({
      kind: 'connection' as const, key: `c:${c.id}`, label: c.label,
      sub: c.config.kind.toUpperCase(), config: c.config,
    })),
    ...datasets.map((d) => ({
      kind: 'dataset' as const, key: `d:${d.id}`, label: d.name || d.original_filename,
      sub: `${d.row_count?.toLocaleString?.() ?? d.row_count} rows · ${d.column_count} cols`, id: d.id,
    })),
  ], [connections, datasets])

  useEffect(() => {
    if (!selectedKey && sources.length) setSelectedKey(sources[0].key)
  }, [sources, selectedKey])

  const selected = sources.find((s) => s.key === selectedKey) ?? null
  const surface = controls.surface || 'dashboard'

  // S6: pre-warm the analytics cache the moment a source is selected so Generate is instant.
  // Fire-and-forget — errors are silently ignored; the actual Generate re-tries if cold.
  useEffect(() => {
    if (!selected) return
    const payload = selected.kind === 'dataset'
      ? { dataset_id: selected.id }
      : { config: selected.config }
    studioApi.warm(payload).catch(() => undefined)
  }, [selectedKey]) // eslint-disable-line react-hooks/exhaustive-deps

  // Smart KPI Recommendation Panel — the moment a source is selected, before any prompt is
  // typed, ask what the platform already knows about it (ranked KPIs, forecast candidates,
  // drivers, business objectives) and show it in place of the generic template grid below.
  useEffect(() => {
    if (!selected) { setRecommendations(null); return }
    let live = true
    setRecommendationsLoading(true)
    const payload = selected.kind === 'dataset'
      ? { dataset_id: selected.id }
      : { config: selected.config }
    studioApi.previewRecommendations(payload)
      .then((r) => { if (live) setRecommendations(r.data) })
      .catch(() => { if (live) setRecommendations(null) })
      .finally(() => { if (live) setRecommendationsLoading(false) })
    return () => { live = false }
  }, [selectedKey]) // eslint-disable-line react-hooks/exhaustive-deps

  const enrichedPrompt = useCallback(() => {
    const bits = [prompt.trim()]
    if (controls.surface) bits.push(controls.surface)
    if (controls.archetype && controls.archetype !== 'auto') bits.push(`${controls.archetype.replace(/_/g, ' ')}`)
    if (controls.density) bits.push(controls.density)
    return bits.filter(Boolean).join('. ')
  }, [prompt, controls])

  const generate = useCallback(async () => {
    if (!selected || !prompt.trim() || generating) return
    setGenerating(true); setError(null)
    try {
      const res = selected.kind === 'dataset'
        ? await studioApi.fromDataset(selected.id)
        : await studioApi.create(selected.config)
      const sid = res.data.session.id
      rememberSession(sid)
      router.push(`/studio/chat/${sid}?q=${encodeURIComponent(enrichedPrompt())}`)
    } catch (e: any) {
      setGenerating(false)
      const detail = e?.response?.data?.detail
      // Credentialed DBs don't persist their password — send the user to reconnect.
      if (selected.kind === 'connection') {
        setError('This database needs to be reconnected (its password isn’t stored). Opening Data Sources…')
        setTimeout(() => router.push('/data'), 1200)
      } else {
        setError(typeof detail === 'string' ? detail : 'Could not open the workspace')
      }
    }
  }, [selected, prompt, generating, enrichedPrompt, router])

  return (
    <div className="relative flex flex-1 min-h-0 overflow-hidden">
      {/* Aurora: ONE left rail (the app nav). The source picker lives in the canvas as a
          single select (not a second rail); semantic controls are a right context panel. */}

      {/* CENTER · library (when sessions exist) + composer */}
      <main className="relative z-10 flex-1 min-w-0 overflow-y-auto">
        <div className="max-w-[720px] mx-auto px-6 py-10 flex flex-col gap-8">

          {/* ── Workspace Library (Phase 24 S3) ───────────────────────────── */}
          {sessions.length > 0 && !showCompose && (
            <WorkspaceLibrary sessions={sessions} onNewAnalysis={() => setShowCompose(true)} router={router} />
          )}

          {/* ── Compose form ──────────────────────────────────────────────── */}
          {(sessions.length === 0 || showCompose) && (
            <>
              {showCompose && (
                <div className="flex items-center justify-between">
                  <h2 className="text-[15px] font-semibold text-foreground">New Analysis</h2>
                  <button onClick={() => setShowCompose(false)}
                    className="text-[12px] text-muted-foreground hover:text-foreground transition-colors">
                    Back to workspace
                  </button>
                </div>
              )}

              {!showCompose && (
                <div className="text-center">
                  <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-primary/25 bg-primary/[0.07] text-primary text-[11px] mb-4">
                    <Sparkles size={12} /> AI Workspace
                  </div>
                  <h1 className="font-display text-[30px] leading-[1.12] font-semibold text-foreground tracking-display">
                    Describe what you want.<br />It builds and you refine.
                  </h1>
                  <p className="text-[13.5px] text-muted-foreground mt-2.5 max-w-[500px] mx-auto leading-relaxed">
                    Pick a database or dataset, describe the goal and tune the controls.
                  </p>
                </div>
              )}

              {/* source + prompt — the source picker (formerly the left rail) sits with the
                  composer it feeds, so the page reads as one canvas, not three columns. */}
              <div className="flex flex-col gap-3">
                <SourceSelect
                  connections={connections}
                  datasets={datasets}
                  selectedKey={selectedKey}
                  selected={selected}
                  onSelect={setSelectedKey}
                  router={router}
                />

                <div className="rounded-xl border border-border bg-card p-4 transition-colors focus-within:border-primary/50">
                  <textarea value={prompt} onChange={(e) => setPrompt(e.target.value)} rows={3}
                    placeholder="e.g. Executive dashboard for revenue growth, customer contribution and demand forecasting."
                    className="w-full bg-transparent resize-none outline-none text-[15px] text-foreground placeholder:text-muted-foreground/40 leading-relaxed" />
                  <div className="flex items-center justify-between pt-3 border-t border-border/50 mt-1.5">
                    <span className="text-[11px] text-muted-foreground min-w-0 truncate">
                      {selected ? `Building from ${selected.label}` : 'Choose a source above'}
                    </span>
                    <button onClick={generate} disabled={!selected || !prompt.trim() || generating}
                      className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg text-[13px] font-semibold text-white disabled:opacity-50 disabled:cursor-not-allowed transition-[transform,filter] hover:brightness-110 active:scale-[0.98]"
                      style={{ background: GRAD }}>
                      {generating ? <Loader2 size={15} className="animate-spin" /> : <Wand2 size={15} />}
                      Generate {surface}
                    </button>
                  </div>
                </div>
                {error && <p className="text-[12px] text-destructive">{error}</p>}
              </div>

              {/* starting points — Smart KPI Recommendation Panel when a source is picked and
                  the platform has real intelligence for it; the generic business-question
                  templates otherwise (no source yet, or the panel came back unavailable).
                  Cards are multi-select: picking one (or several) fills the prompt box above,
                  it never generates by itself — the existing Generate button does that once,
                  after the user is done combining KPIs/forecasts/drivers/objectives. */}
              {selected && (recommendationsLoading || recommendations?.available) ? (
                <SmartStartingPoints data={recommendations} loading={recommendationsLoading}
                                    onSelectionChange={(text) => setPrompt(text)} />
              ) : (
                <div>
                  <div className="text-[11px] font-semibold text-muted-foreground/70 tracking-[-0.005em] text-center mb-3">Start with a business question</div>
                  <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                    {BUSINESS_QUESTIONS.map((bq) => {
                      const Icon = BQ_ICON[bq.icon] ?? TrendingUp
                      const SurfIcon = bq.surface === 'presentation' ? MonitorPlay : LayoutDashboard
                      return (
                        <button key={bq.id} onClick={() => setPrompt(bq.prompt)}
                          className="group text-left rounded-xl border border-border bg-card/40 hover:border-primary/40 hover:bg-card/80 transition-colors p-3">
                          <div className="flex items-center justify-between mb-2">
                            <div className="w-7 h-7 rounded-lg bg-primary/10 border border-primary/15 flex items-center justify-center">
                              <Icon size={13} className="text-primary/80" />
                            </div>
                            <SurfIcon size={11} className="text-muted-foreground/40 group-hover:text-primary/60 transition-colors" />
                          </div>
                          <div className="text-[12px] font-medium text-foreground/90 leading-snug">{bq.label}</div>
                        </button>
                      )
                    })}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </main>

      {/* RIGHT · semantic controls */}
      <aside className="relative z-10 w-[272px] shrink-0 border-l border-border bg-card/30 overflow-y-auto p-4">
        <div className="flex items-center gap-1.5 text-[11px] font-semibold text-muted-foreground tracking-[-0.005em] mb-4">
          <Wand2 size={12} /> Semantic controls
        </div>
        <SemanticControls intent={null} plan={null} controls={controls}
          onControl={(f, v) => setControls((c) => ({ ...c, [f]: v }))} />
      </aside>
    </div>
  )
}

// ── Workspace Library (Phase 24 S3) ──────────────────────────────────────────

function _timeAgo(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime()
  const min = Math.floor(diff / 60000)
  if (min < 2) return 'just now'
  if (min < 60) return `${min}m ago`
  const hr = Math.floor(min / 60)
  if (hr < 24) return `${hr}h ago`
  const d = Math.floor(hr / 24)
  return d === 1 ? 'yesterday' : `${d}d ago`
}

const SURF_ICON: Record<string, React.ElementType> = {
  dashboard: LayoutDashboard, presentation: MonitorPlay, memo: FileText,
}

function WorkspaceLibrary({
  sessions, onNewAnalysis, router,
}: {
  sessions: StudioSessionSummary[]
  onNewAnalysis: () => void
  router: ReturnType<typeof useRouter>
}) {
  return (
    <div className="flex flex-col gap-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-[22px] font-semibold text-foreground tracking-display">
            Your workspace
          </h1>
          <p className="text-[12.5px] text-muted-foreground mt-0.5">
            <span className="tabular-nums">{sessions.length}</span> recent {sessions.length === 1 ? 'session' : 'sessions'} &mdash; pick up where you left off.
          </p>
        </div>
        <button
          onClick={onNewAnalysis}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-[12.5px] font-semibold text-white transition-[transform,filter] hover:brightness-110 active:scale-[0.98]"
          style={{ background: GRAD }}
        >
          <Plus size={14} /> New Analysis
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        {sessions.slice(0, 8).map((s) => (
          <WorkspaceCard key={s.id} session={s} router={router} />
        ))}
      </div>
    </div>
  )
}

function WorkspaceCard({
  session: s, router,
}: {
  session: StudioSessionSummary
  router: ReturnType<typeof useRouter>
}) {
  const primaryArtifact = s.artifact_list?.[0] ?? null
  const surfaceColors: Record<string, string> = {
    dashboard: '#0C5B52', presentation: '#0284c7', memo: '#b45309',
  }
  const primaryColor = primaryArtifact ? (surfaceColors[primaryArtifact.kind] ?? '#0C5B52') : '#0C5B52'

  return (
    <div className="group rounded-xl border border-border bg-card hover:border-primary/30 hover:bg-secondary/40 transition-colors overflow-hidden">
      <div className="p-4 flex flex-col gap-3">
        {/* header */}
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="text-[13.5px] font-semibold text-foreground truncate leading-tight">{s.title}</div>
            <div className="text-[11px] text-muted-foreground/60 mt-0.5 flex items-center gap-1.5">
              <span className="truncate">{s.source_name}</span>
              <span>&middot;</span>
              <span className="shrink-0">{_timeAgo(s.updated_at)}</span>
            </div>
          </div>
          {/* surface chips */}
          <div className="flex items-center gap-1 shrink-0">
            {s.surfaces.map((kind) => {
              const Icon = SURF_ICON[kind] ?? LayoutDashboard
              return (
                <span key={kind}
                  className="inline-flex items-center justify-center w-6 h-6 rounded-lg bg-muted/50 text-muted-foreground"
                  title={kind}>
                  <Icon size={12} />
                </span>
              )
            })}
          </div>
        </div>

        {/* meta */}
        <div className="flex items-center gap-3 text-[11px] text-muted-foreground/60">
          <span className="flex items-center gap-1"><MessageSquare size={10} /> <span className="tabular-nums">{s.turns}</span> {s.turns === 1 ? 'turn' : 'turns'}</span>
          <span className="flex items-center gap-1"><LayoutDashboard size={10} /> <span className="tabular-nums">{s.artifacts}</span> artifact{s.artifacts !== 1 ? 's' : ''}</span>
        </div>

        {/* actions */}
        <div className="flex items-center gap-2 mt-1">
          {primaryArtifact && (
            <a
              href={primaryArtifact.route}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[12px] font-semibold text-white transition-[transform,filter] hover:brightness-110 shrink-0"
              style={{ background: primaryColor }}
              onClick={(e) => e.stopPropagation()}
            >
              Open <ExternalLink size={11} />
            </a>
          )}
          <button
            onClick={() => router.push(`/studio/chat/${s.id}`)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-[12px] text-muted-foreground hover:text-foreground hover:bg-muted/40 border border-transparent hover:border-border/50 transition-colors"
          >
            <MessageSquare size={11} /> Continue in chat
          </button>
          {s.artifact_list && s.artifact_list.length > 1 && (
            <span className="text-[10.5px] text-muted-foreground/50 ml-auto">
              +{s.artifact_list.length - 1} more
            </span>
          )}
        </div>
      </div>
    </div>
  )
}

function SectionLabel({ children, icon: Icon }: { children: React.ReactNode; icon: React.ElementType }) {
  return (
    <div className="flex items-center gap-1.5 text-[10.5px] font-semibold text-muted-foreground/70 tracking-[-0.005em] mb-2">
      <Icon size={11} /> {children}
    </div>
  )
}

function SourceRow({ on, icon: Icon, label, sub, onClick }: {
  on: boolean; icon: React.ElementType; label: string; sub: string; onClick: () => void
}) {
  return (
    <button onClick={onClick}
      className={cn('w-full flex items-center gap-2 px-2.5 py-2 rounded-xl text-left border transition-colors',
        on ? 'border-primary/45 bg-primary/10 text-primary' : 'border-transparent text-muted-foreground hover:bg-muted/40 hover:text-foreground')}>
      <Icon size={13} className="shrink-0" />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-[12px]">{label}</span>
        <span className="block truncate text-[10px] text-muted-foreground/60">{sub}</span>
      </span>
      {on && <ChevronRight size={13} className="shrink-0 opacity-70" />}
    </button>
  )
}

function Empty({ children }: { children: React.ReactNode }) {
  return <p className="text-[11px] text-muted-foreground/50 px-2.5 py-1">{children}</p>
}

// The source picker — what used to be the second left rail, now a single in-canvas select.
// Groups saved databases + datasets, with connect/upload as the footer actions. Closing the
// menu on an outside click; the panel is full-width of its anchor so it never clips.
function SourceSelect({
  connections, datasets, selectedKey, selected, onSelect, router,
}: {
  connections: SavedConnection[]
  datasets: Dataset[]
  selectedKey: string | null
  selected: Source | null
  onSelect: (k: string) => void
  router: ReturnType<typeof useRouter>
}) {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const onDoc = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false) }
    document.addEventListener('mousedown', onDoc)
    return () => document.removeEventListener('mousedown', onDoc)
  }, [open])

  const noSources = connections.length === 0 && datasets.length === 0
  const SelIcon = selected ? (selected.kind === 'connection' ? Database : Table2) : Plus

  return (
    <div ref={ref} className="relative">
      <button
        onClick={() => setOpen((o) => !o)}
        className="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl border border-border bg-card hover:border-primary/30 transition-colors text-left">
        <div className="w-8 h-8 rounded-lg bg-primary/10 border border-primary/15 grid place-items-center shrink-0">
          <SelIcon size={15} className="text-primary" />
        </div>
        <span className="min-w-0 flex-1">
          <span className="block text-[10.5px] text-muted-foreground">Source</span>
          <span className="block truncate text-[13px] font-medium text-foreground">
            {selected ? selected.label : noSources ? 'No sources yet' : 'Select a source'}
          </span>
        </span>
        <ChevronDown size={16} className={cn('text-muted-foreground/60 shrink-0 transition-transform', open && 'rotate-180')} />
      </button>

      {open && (
        <div className="absolute left-0 right-0 top-[calc(100%+6px)] z-30 rounded-xl border border-border bg-card shadow-lg overflow-hidden">
          <div className="max-h-[300px] overflow-y-auto p-2 space-y-1">
            {connections.length > 0 && <SectionLabel icon={Database}>Databases</SectionLabel>}
            {connections.map((c) => (
              <SourceRow key={`c:${c.id}`} on={selectedKey === `c:${c.id}`} icon={Database}
                label={c.label} sub={c.config.kind.toUpperCase()}
                onClick={() => { onSelect(`c:${c.id}`); setOpen(false) }} />
            ))}
            {datasets.length > 0 && <SectionLabel icon={Table2}>Datasets</SectionLabel>}
            {datasets.map((d) => (
              <SourceRow key={`d:${d.id}`} on={selectedKey === `d:${d.id}`} icon={Table2}
                label={d.name || d.original_filename}
                sub={`${d.row_count?.toLocaleString?.() ?? d.row_count} rows`}
                onClick={() => { onSelect(`d:${d.id}`); setOpen(false) }} />
            ))}
            {noSources && <Empty>No saved sources yet — connect or upload below.</Empty>}
          </div>
          <div className="flex items-center gap-1 border-t border-border/60 p-1.5">
            <button onClick={() => router.push('/data')}
              className="flex-1 flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[11.5px] text-primary/90 hover:bg-primary/[0.06] transition-colors">
              <Plug size={12} /> Connect database
            </button>
            <button onClick={() => router.push('/datasets')}
              className="flex-1 flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[11.5px] text-primary/90 hover:bg-primary/[0.06] transition-colors">
              <Upload size={12} /> Upload CSV
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
