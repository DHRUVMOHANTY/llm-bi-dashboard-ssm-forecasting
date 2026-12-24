'use client'

import { useState, useRef, useCallback } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import {
  UploadCloud, Database, FileText,
  AlertCircle, Loader2, ArrowRight,
} from 'lucide-react'
import { datasetsApi } from '@/shared/utilities/api'
import type { Dataset } from '@/shared/schema_types'
import { cn } from '@/shared/utilities/cn'
import { PageHeader } from '@/shared/components/PageHeader'

// ── Status badge ──────────────────────────────────────────────────────────────

function StatusBadge({ status }: { status: Dataset['status'] }) {
  const config: Record<Dataset['status'], { label: string; className: string; spin?: boolean }> = {
    ready:     { label: 'Ready',      className: 'text-emerald-400 bg-emerald-400/10' },
    uploading: { label: 'Processing', className: 'text-amber-400 bg-amber-400/10', spin: true },
    error:     { label: 'Error',      className: 'text-destructive bg-destructive/10' },
  }
  const { label, className, spin } = config[status]
  return (
    <span className={cn('inline-flex items-center gap-1.5 text-xs px-2 py-0.5 rounded-full font-medium', className)}>
      <span className={cn('w-1.5 h-1.5 rounded-full bg-current', spin && 'animate-pulse')} />
      {label}
    </span>
  )
}

// ── Dataset card ──────────────────────────────────────────────────────────────

function DatasetCard({ dataset }: { dataset: Dataset }) {
  const numericCount     = dataset.columns_metadata.filter(c => c.dtype === 'numeric').length
  const temporalCount    = dataset.columns_metadata.filter(c => c.dtype === 'temporal').length
  const categoricalCount = dataset.columns_metadata.filter(c => c.dtype === 'categorical').length

  // Aurora: the column-type breakdown is metadata, not status — no chip rainbow (X5).
  // One quiet monochrome line; the type is carried by the word, the count is tabular-mono.
  const dtypes = [
    [numericCount, 'numeric'], [temporalCount, 'temporal'], [categoricalCount, 'categorical'],
  ].filter(([n]) => (n as number) > 0) as [number, string][]

  return (
    <Link
      href={`/datasets/${dataset.id}`}
      className="group relative flex flex-col rounded-xl border border-border bg-card p-5 transition-colors duration-200 hover:border-primary/30 hover:bg-secondary/40"
    >
      <div className="flex items-start justify-between mb-3.5">
        <div className="w-10 h-10 rounded-xl bg-primary/10 border border-primary/15 flex items-center justify-center text-primary">
          <FileText size={18} />
        </div>
        <StatusBadge status={dataset.status} />
      </div>

      <h2 className="text-[14px] font-semibold text-foreground truncate group-hover:text-primary transition-colors">
        {dataset.name || dataset.original_filename}
      </h2>
      <p className="text-[11px] text-muted-foreground font-mono uppercase mt-0.5">{dataset.file_type}</p>

      <div className="flex flex-wrap gap-x-3 gap-y-0.5 mt-3 text-[11px] text-muted-foreground">
        {dtypes.map(([n, label]) => (
          <span key={label}>
            <span className="text-foreground/80 tabular-nums" style={{ fontFamily: 'var(--font-mono)' }}>{n}</span> {label}
          </span>
        ))}
      </div>

      <div className="flex items-center justify-between mt-4 pt-3.5 border-t border-border/50">
        <div className="flex gap-3 text-[11px] text-muted-foreground">
          <span><span className="text-foreground/90 font-medium tabular-nums" style={{ fontFamily: 'var(--font-mono)' }}>{dataset.row_count.toLocaleString()}</span> rows</span>
          <span><span className="text-foreground/90 font-medium tabular-nums" style={{ fontFamily: 'var(--font-mono)' }}>{dataset.column_count}</span> cols</span>
        </div>
        <ArrowRight size={16} className="text-muted-foreground/30 group-hover:text-primary group-hover:translate-x-0.5 transition-[color,transform]" />
      </div>
    </Link>
  )
}

// ── Upload zone ────────────────────────────────────────────────────────────────

function UploadZone({ onFile }: { onFile: (f: File) => void }) {
  const [isDragging, setIsDragging] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const validate = (file: File): string | null => {
    const ext = '.' + (file.name.split('.').pop()?.toLowerCase() ?? '')
    if (!['.csv', '.xlsx', '.xls', '.json'].includes(ext)) {
      return 'Unsupported file type. Use CSV, Excel, or JSON.'
    }
    if (file.size > 100 * 1024 * 1024) {
      return 'File too large. Maximum size is 100MB.'
    }
    return null
  }

  const handle = (file: File) => {
    const err = validate(file)
    if (err) { alert(err); return }
    onFile(file)
  }

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(false)
    const file = e.dataTransfer.files[0]
    if (file) handle(file)
  }

  return (
    <div
      onDragOver={(e) => { e.preventDefault(); setIsDragging(true) }}
      onDragLeave={() => setIsDragging(false)}
      onDrop={onDrop}
      onClick={() => fileInputRef.current?.click()}
      className={cn(
        'relative rounded-xl border-2 border-dashed transition-[color,background-color,border-color,transform] cursor-pointer',
        'p-10 flex flex-col items-center justify-center gap-3 text-center',
        isDragging
          ? 'border-primary/60 bg-primary/5 scale-[1.01]'
          : 'border-border hover:border-primary/30 hover:bg-muted/5',
      )}
    >
      <input
        ref={fileInputRef}
        type="file"
        accept=".csv,.xlsx,.xls,.json"
        className="hidden"
        onChange={(e) => { const f = e.target.files?.[0]; if (f) handle(f); e.target.value = '' }}
      />
      <div className="w-12 h-12 rounded-2xl bg-primary/10 flex items-center justify-center mb-1">
        <UploadCloud size={20} className="text-primary" />
      </div>
      <div>
        <p className="text-sm font-medium text-foreground">
          Drop your file here, or <span className="text-primary">browse</span>
        </p>
        <p className="text-xs text-muted-foreground mt-1.5">
          CSV · Excel · JSON · up to 100MB
        </p>
      </div>
    </div>
  )
}

// ── Page ──────────────────────────────────────────────────────────────────────

export default function DatasetsPage() {
  const router = useRouter()
  const queryClient = useQueryClient()

  const { data: datasets, isLoading } = useQuery<Dataset[], Error>({
    queryKey: ['datasets'],
    queryFn: () => datasetsApi.list().then(r => r.data),
    // Re-poll while any dataset is still processing
    refetchInterval: (query) => {
      const data = query.state.data
      return Array.isArray(data) && data.some(d => d.status === 'uploading') ? 3_000 : false
    },
  })

  const uploadMutation = useMutation({
    mutationFn: (file: File) => datasetsApi.upload(file).then(r => r.data),
    onSuccess: (dataset) => {
      queryClient.invalidateQueries({ queryKey: ['datasets'] })
      router.push(`/datasets/${dataset.id}`)
    },
  })

  return (
    <main className="flex-1 overflow-auto p-7">
      <div className="max-w-7xl mx-auto">
        <PageHeader
          title="Datasets"
          subtitle="Upload a CSV, Excel, or JSON file to generate AI dashboards"
          count={datasets?.length}
          countLabel="datasets"
        />

        <div className="space-y-8">
        {/* Upload */}
        {uploadMutation.isPending ? (
          <div className="rounded-xl border border-border/60 p-10 flex flex-col items-center gap-3 text-center">
            <Loader2 size={20} className="text-primary animate-spin" />
            <p className="text-sm font-medium text-foreground">Uploading and parsing…</p>
            <p className="text-xs text-muted-foreground font-mono">{uploadMutation.variables?.name}</p>
          </div>
        ) : (
          <UploadZone onFile={(f) => uploadMutation.mutate(f)} />
        )}

        {uploadMutation.isError && (
          <div className="flex items-center gap-2 text-xs text-destructive bg-destructive/10 px-3 py-2.5 rounded-lg border border-destructive/20">
            <AlertCircle size={13} />
            {(uploadMutation.error as Error)?.message ?? 'Upload failed — check backend connection'}
          </div>
        )}

        {/* Dataset library */}
        {isLoading && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {Array.from({ length: 3 }).map((_, i) => (
              <div key={i} className="rounded-xl border border-border bg-card/50 p-4 space-y-3 animate-pulse h-32" />
            ))}
          </div>
        )}

        {!isLoading && datasets?.length === 0 && (
          <div className="flex flex-col items-center justify-center py-16 gap-2 text-center">
            <Database size={22} className="text-muted-foreground/30" />
            <p className="text-sm text-muted-foreground">No datasets yet</p>
            <p className="text-xs text-muted-foreground/50">Upload your first file above</p>
          </div>
        )}

        {datasets && datasets.length > 0 && (
          <div>
            <h2 className="text-[11px] font-semibold text-muted-foreground/60 tracking-[-0.005em] mb-3">
              Your datasets
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {datasets.map((d) => <DatasetCard key={d.id} dataset={d} />)}
            </div>
          </div>
        )}
        </div>
      </div>
    </main>
  )
}
