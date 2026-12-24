'use client'

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import Link from 'next/link'
import {
  ArrowLeft, Database, AlertCircle, Loader2,
  Sparkles, CheckCircle2, ChevronRight, LayoutDashboard, MonitorPlay,
} from 'lucide-react'
import { datasetsApi, generateApi } from '@/shared/utilities/api'
import type { Dataset, GeneratedDashboardResponse, GeneratedPresentationResponse } from '@/shared/schema_types'
import { cn } from '@/shared/utilities/cn'

// ── Column type pill ──────────────────────────────────────────────────────────

const DTYPE_STYLES: Record<string, string> = {
  numeric:     'bg-blue-500/10 text-blue-400 border border-blue-500/20',
  temporal:    'bg-violet-500/10 text-violet-400 border border-violet-500/20',
  categorical: 'bg-amber-500/10 text-amber-400 border border-amber-500/20',
}

// ── Generation pipeline stages (visual only) ──────────────────────────────────

const PIPELINE_STAGES = [
  'Semantic parse',
  'Computing widget data',
  'Transformer inference',
  'Assembling schema',
  'Validating + repair',
]

// ── Generate panel ────────────────────────────────────────────────────────────

function GeneratePanel({ datasetId, isReady }: { datasetId: string; isReady: boolean }) {
  const [verbosity, setVerbosity] = useState<'minimal' | 'medium' | 'detailed'>('medium')
  const [result, setResult] = useState<GeneratedDashboardResponse | null>(null)
  const queryClient = useQueryClient()

  const mutation = useMutation({
    mutationFn: () =>
      generateApi.dashboard({ dataset_id: datasetId, verbosity }).then(r => r.data),
    onSuccess: (data) => {
      // Drop any cached copy of this id so the view route refetches the fresh schema
      // (covers regenerating at the same detail level).
      queryClient.removeQueries({ queryKey: ['dashboard', data.dashboardId] })
      setResult(data)
    },
  })

  const estimatedSeconds = { minimal: 8, medium: 18, detailed: 30 }[verbosity]

  // Success state
  if (result) {
    return (
      <div className="glass rounded-xl p-4 space-y-4 animate-slide-up">
        <div className="flex items-center gap-2 text-xs text-emerald-400">
          <CheckCircle2 size={13} />
          <span className="font-medium">Dashboard generated</span>
          <span className="text-muted-foreground ml-auto">{result.stats.generation_time_s}s</span>
        </div>

        {result.stats.fallback_used && (
          <p className="text-[11px] text-muted-foreground bg-muted/30 rounded-lg px-3 py-2">
            Transformer was offline — deterministic fallback used. Schema is complete.
          </p>
        )}

        <div className="grid grid-cols-2 gap-2 text-xs">
          <div className="bg-muted/20 rounded-lg px-3 py-2">
            <p className="text-muted-foreground">Prompts</p>
            <p className="font-semibold text-foreground mt-0.5">
              {result.stats.prompts_succeeded}/{result.stats.prompts_fired}
            </p>
          </div>
          <div className="bg-muted/20 rounded-lg px-3 py-2">
            <p className="text-muted-foreground">Widgets</p>
            <p className="font-semibold text-foreground mt-0.5">
              {result.schema.widgets?.length ?? '—'}
            </p>
          </div>
        </div>

        <Link
          href={`/dashboard/${result.dashboardId}`}
          className="flex items-center justify-center gap-2 w-full py-2.5 rounded-lg bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90 transition-colors"
        >
          <LayoutDashboard size={14} />
          View Dashboard
          <ChevronRight size={13} />
        </Link>

        <button
          onClick={() => { setResult(null); mutation.reset() }}
          className="w-full py-1.5 text-xs text-muted-foreground hover:text-foreground transition-colors"
        >
          Generate again
        </button>
      </div>
    )
  }

  // Generating state
  if (mutation.isPending) {
    return (
      <div className="glass rounded-xl p-4 space-y-3 animate-slide-up">
        <div className="flex items-center gap-2 text-xs text-primary">
          <Loader2 size={13} className="animate-spin" />
          <span className="font-medium">Running AI pipeline…</span>
        </div>
        <div className="space-y-2">
          {PIPELINE_STAGES.map((stage, i) => (
            <div key={stage} className="flex items-center gap-2.5 text-xs text-muted-foreground">
              <div
                className="w-1.5 h-1.5 rounded-full bg-primary/50 animate-pulse shrink-0"
                style={{ animationDelay: `${i * 300}ms` }}
              />
              {stage}
            </div>
          ))}
        </div>
        <p className="text-[11px] text-muted-foreground/60 pt-1">
          ~{estimatedSeconds}s with transformer · fallback always available
        </p>
      </div>
    )
  }

  // Default state
  return (
    <div className="glass rounded-xl p-4 space-y-4">
      <h3 className="text-xs font-semibold text-foreground uppercase tracking-wider">
        Generate
      </h3>

      {/* Verbosity toggle */}
      <div className="space-y-1.5">
        <label className="text-xs text-muted-foreground">Detail level</label>
        <div className="flex rounded-lg border border-border overflow-hidden">
          {(['minimal', 'medium', 'detailed'] as const).map((v) => (
            <button
              key={v}
              onClick={() => setVerbosity(v)}
              className={cn(
                'flex-1 py-1.5 text-xs transition-colors capitalize',
                verbosity === v
                  ? 'bg-primary/10 text-primary font-medium'
                  : 'text-muted-foreground hover:text-foreground hover:bg-muted/30',
              )}
            >
              {v}
            </button>
          ))}
        </div>
        <p className="text-[11px] text-muted-foreground">
          {verbosity === 'minimal' && 'Executive snapshot · 3 hero KPIs · 1 chart · spacious'}
          {verbosity === 'medium'  && 'Management review · 4 KPIs · 3 charts · table'}
          {verbosity === 'detailed' && 'Strategy deck · 6 KPIs · 4 charts · table · forecast'}
        </p>
      </div>

      {/* Error */}
      {mutation.isError && (
        <div className="flex items-start gap-2 text-xs text-destructive bg-destructive/10 px-3 py-2 rounded-lg border border-destructive/20">
          <AlertCircle size={12} className="mt-0.5 shrink-0" />
          <span>{(mutation.error as Error)?.message ?? 'Generation failed'}</span>
        </div>
      )}

      <button
        onClick={() => mutation.mutate()}
        disabled={!isReady}
        className={cn(
          'flex items-center justify-center gap-2 w-full py-2.5 rounded-lg text-sm font-medium transition-colors',
          isReady
            ? 'bg-primary text-primary-foreground hover:bg-primary/90'
            : 'bg-muted/40 text-muted-foreground cursor-not-allowed',
        )}
      >
        <Sparkles size={14} />
        Generate Dashboard
      </button>

      {!isReady && (
        <p className="text-[11px] text-muted-foreground text-center">
          Dataset is still processing…
        </p>
      )}
    </div>
  )
}

// ── Generate Presentation Panel ───────────────────────────────────────────────

const PRES_STAGES = ['Semantic parse', 'Slide data compute', 'Transformer inference', 'Assembling slides']

function GeneratePresentationPanel({ datasetId, isReady }: { datasetId: string; isReady: boolean }) {
  const [verbosity, setVerbosity] = useState<'minimal' | 'medium' | 'detailed'>('detailed')
  const [result, setResult] = useState<GeneratedPresentationResponse | null>(null)
  const queryClient = useQueryClient()

  const mutation = useMutation({
    mutationFn: () =>
      generateApi.presentation({ dataset_id: datasetId, verbosity }).then(r => r.data),
    onSuccess: (data) => {
      // Drop any cached copy of this id so the view route refetches the fresh schema.
      queryClient.removeQueries({ queryKey: ['presentation', data.presentationId] })
      setResult(data)
    },
  })

  if (result) {
    return (
      <div className="glass rounded-xl p-4 space-y-3 animate-slide-up">
        <div className="flex items-center gap-2 text-xs text-emerald-400">
          <CheckCircle2 size={13} />
          <span className="font-medium">Presentation ready</span>
          <span className="text-muted-foreground ml-auto">{result.stats.generation_time_s}s</span>
        </div>
        <div className="grid grid-cols-2 gap-2 text-xs">
          <div className="bg-muted/20 rounded-lg px-3 py-2">
            <p className="text-muted-foreground">Slides</p>
            <p className="font-semibold text-foreground mt-0.5">{result.schema.slideCount as number ?? '—'}</p>
          </div>
          <div className="bg-muted/20 rounded-lg px-3 py-2">
            <p className="text-muted-foreground">Prompts</p>
            <p className="font-semibold text-foreground mt-0.5">{result.stats.prompts_succeeded}/{result.stats.prompts_fired}</p>
          </div>
        </div>
        <Link
          href={`/presentation/${result.presentationId}`}
          className="flex items-center justify-center gap-2 w-full py-2.5 rounded-lg bg-violet-600 text-white text-sm font-medium hover:bg-violet-500 transition-colors"
        >
          <MonitorPlay size={14} />
          View Presentation
          <ChevronRight size={13} />
        </Link>
        <button
          onClick={() => { setResult(null); mutation.reset() }}
          className="w-full py-1.5 text-xs text-muted-foreground hover:text-foreground transition-colors"
        >
          Generate again
        </button>
      </div>
    )
  }

  if (mutation.isPending) {
    return (
      <div className="glass rounded-xl p-4 space-y-3 animate-slide-up">
        <div className="flex items-center gap-2 text-xs text-violet-400">
          <Loader2 size={13} className="animate-spin" />
          <span className="font-medium">Building slides…</span>
        </div>
        <div className="space-y-2">
          {PRES_STAGES.map((stage, i) => (
            <div key={stage} className="flex items-center gap-2.5 text-xs text-muted-foreground">
              <div className="w-1.5 h-1.5 rounded-full bg-violet-400/50 animate-pulse shrink-0" style={{ animationDelay: `${i * 300}ms` }} />
              {stage}
            </div>
          ))}
        </div>
      </div>
    )
  }

  return (
    <div className="glass rounded-xl p-4 space-y-4">
      <h3 className="text-xs font-semibold text-foreground uppercase tracking-wider">
        Generate Presentation
      </h3>
      <div className="space-y-1.5">
        <label className="text-xs text-muted-foreground">Detail level</label>
        <div className="flex rounded-lg border border-border overflow-hidden">
          {(['minimal', 'medium', 'detailed'] as const).map((v) => (
            <button
              key={v}
              onClick={() => setVerbosity(v)}
              className={cn(
                'flex-1 py-1.5 text-xs transition-colors capitalize',
                verbosity === v
                  ? 'bg-violet-500/10 text-violet-400 font-medium'
                  : 'text-muted-foreground hover:text-foreground hover:bg-muted/30',
              )}
            >
              {v}
            </button>
          ))}
        </div>
        <p className="text-[11px] text-muted-foreground">
          {verbosity === 'minimal'  && 'Snapshot · hero + stat + KPIs + 1 chart (~4 slides)'}
          {verbosity === 'medium'   && 'Review · KPIs + 2 charts + forecast + insights (~6 slides)'}
          {verbosity === 'detailed' && 'Strategy deck · narrative + charts + forecast + recommendations + summary (~9 slides)'}
        </p>
      </div>

      {mutation.isError && (
        <div className="flex items-start gap-2 text-xs text-destructive bg-destructive/10 px-3 py-2 rounded-lg border border-destructive/20">
          <AlertCircle size={12} className="mt-0.5 shrink-0" />
          <span>{(mutation.error as Error)?.message ?? 'Generation failed'}</span>
        </div>
      )}

      <button
        onClick={() => mutation.mutate()}
        disabled={!isReady}
        className={cn(
          'flex items-center justify-center gap-2 w-full py-2.5 rounded-lg text-sm font-medium transition-colors',
          isReady
            ? 'bg-violet-600 text-white hover:bg-violet-500'
            : 'bg-muted/40 text-muted-foreground cursor-not-allowed',
        )}
      >
        <MonitorPlay size={14} />
        Generate Presentation
      </button>
    </div>
  )
}

// ── Page ──────────────────────────────────────────────────────────────────────

export default function DatasetDetailPage({ params }: { params: { id: string } }) {
  const { id } = params

  const { data: dataset, isLoading, isError } = useQuery<Dataset, Error>({
    queryKey: ['dataset', id],
    queryFn: () => datasetsApi.get(id).then(r => r.data),
    // Re-fetch while still processing
    refetchInterval: (query) =>
      query.state.data?.status === 'uploading' ? 2_000 : false,
  })

  if (isLoading) {
    return (
      <div className="flex flex-col flex-1 min-h-0">
        <div className="px-6 py-4 border-b border-border">
          <div className="h-4 w-52 rounded bg-muted/40 animate-pulse" />
          <div className="h-3 w-36 rounded bg-muted/30 animate-pulse mt-2" />
        </div>
        <div className="p-6 space-y-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-10 rounded-lg bg-muted/20 animate-pulse" />
          ))}
        </div>
      </div>
    )
  }

  if (isError || !dataset) {
    return (
      <div className="flex flex-col flex-1 min-h-0 items-center justify-center gap-3 text-center">
        <AlertCircle size={20} className="text-destructive" />
        <p className="text-sm text-muted-foreground">Dataset not found</p>
        <Link href="/datasets" className="text-xs text-primary hover:underline">
          ← Back to Datasets
        </Link>
      </div>
    )
  }

  return (
    <div className="flex flex-col flex-1 min-h-0 overflow-auto">
      {/* Page header */}
      <div className="flex items-center gap-3 px-6 py-4 border-b border-border shrink-0">
        <Link
          href="/datasets"
          className="text-muted-foreground hover:text-foreground transition-colors shrink-0"
        >
          <ArrowLeft size={16} />
        </Link>
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-7 h-7 rounded-md bg-muted/40 flex items-center justify-center shrink-0">
            <Database size={13} className="text-muted-foreground" />
          </div>
          <div className="min-w-0">
            <h1 className="text-sm font-semibold text-foreground truncate">
              {dataset.name || dataset.original_filename}
            </h1>
            <p className="text-xs text-muted-foreground">
              {dataset.row_count.toLocaleString()} rows
              {' · '}{dataset.column_count} columns
              {' · '}{dataset.file_type.toUpperCase()}
            </p>
          </div>
        </div>
        <div className="ml-auto shrink-0">
          <span className={cn(
            'text-xs px-2 py-0.5 rounded-full font-medium',
            dataset.status === 'ready'
              ? 'bg-emerald-500/10 text-emerald-400'
              : dataset.status === 'uploading'
                ? 'bg-amber-500/10 text-amber-400'
                : 'bg-destructive/10 text-destructive',
          )}>
            {dataset.status}
          </span>
        </div>
      </div>

      {/* Body: schema table + action panel */}
      <div className="flex-1 p-6 grid grid-cols-1 lg:grid-cols-[1fr_280px] gap-6 items-start max-w-6xl">
        {/* Schema table */}
        <div>
          <h2 className="text-xs font-semibold text-muted-foreground/70 uppercase tracking-wider mb-3">
            Schema · {dataset.columns_metadata.length} fields detected
          </h2>
          <div className="glass rounded-xl overflow-hidden">
            <table className="w-full">
              <thead>
                <tr className="border-b border-border/60 text-[11px] text-muted-foreground">
                  <th className="text-left px-4 py-3 font-medium">Field</th>
                  <th className="text-left px-4 py-3 font-medium">Type</th>
                  <th className="text-left px-4 py-3 font-medium hidden sm:table-cell">Sample</th>
                  <th className="text-right px-4 py-3 font-medium hidden md:table-cell">Unique</th>
                  <th className="text-right px-4 py-3 font-medium hidden md:table-cell">Nulls</th>
                </tr>
              </thead>
              <tbody>
                {dataset.columns_metadata.map((col, i) => (
                  <tr
                    key={col.name}
                    className={cn(
                      'border-b border-border/30 last:border-0 text-xs',
                      i % 2 === 1 && 'bg-muted/5',
                    )}
                  >
                    <td className="px-4 py-2.5 font-mono text-foreground font-medium">{col.name}</td>
                    <td className="px-4 py-2.5">
                      <span className={cn('text-[11px] px-2 py-0.5 rounded-md font-medium', DTYPE_STYLES[col.dtype] ?? '')}>
                        {col.dtype}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-muted-foreground font-mono hidden sm:table-cell max-w-[160px] truncate">
                      {col.sample_values.slice(0, 2).map(String).join(', ')}
                    </td>
                    <td className="px-4 py-2.5 text-right text-muted-foreground hidden md:table-cell">
                      {col.unique_count.toLocaleString()}
                    </td>
                    <td className="px-4 py-2.5 text-right hidden md:table-cell">
                      {col.null_count > 0 ? (
                        <span className="text-warning">{col.null_count}</span>
                      ) : (
                        <span className="text-muted-foreground/40">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Column type summary */}
          <div className="flex gap-4 mt-3 text-xs text-muted-foreground">
            <span>
              <span className="text-blue-400 font-medium">
                {dataset.columns_metadata.filter(c => c.dtype === 'numeric').length}
              </span> numeric
            </span>
            <span>
              <span className="text-violet-400 font-medium">
                {dataset.columns_metadata.filter(c => c.dtype === 'temporal').length}
              </span> temporal
            </span>
            <span>
              <span className="text-amber-400 font-medium">
                {dataset.columns_metadata.filter(c => c.dtype === 'categorical').length}
              </span> categorical
            </span>
          </div>
        </div>

        {/* Action panel */}
        <div className="space-y-4">
          <GeneratePanel datasetId={id} isReady={dataset.status === 'ready'} />
          <GeneratePresentationPanel datasetId={id} isReady={dataset.status === 'ready'} />

          {/* Dataset metadata */}
          <div className="glass rounded-xl p-4 space-y-3">
            <h3 className="text-[11px] font-semibold text-muted-foreground/70 uppercase tracking-wider">
              Info
            </h3>
            <div className="grid grid-cols-2 gap-x-4 gap-y-2 text-xs">
              <div>
                <p className="text-muted-foreground">Format</p>
                <p className="font-medium text-foreground uppercase">{dataset.file_type}</p>
              </div>
              <div>
                <p className="text-muted-foreground">ID</p>
                <p className="font-mono text-foreground truncate">{id.slice(0, 8)}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Rows</p>
                <p className="font-medium text-foreground">{dataset.row_count.toLocaleString()}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Columns</p>
                <p className="font-medium text-foreground">{dataset.column_count}</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
