'use client'

import { useQuery } from '@tanstack/react-query'
import Link from 'next/link'
import { MonitorPlay, AlertCircle, RefreshCw, ArrowRight } from 'lucide-react'
import { presentationsApi, type PresentationMeta } from '@/shared/utilities/api'
import { cn } from '@/shared/utilities/cn'
import { PageHeader } from '@/shared/components/PageHeader'

const VERBOSITY_COLORS: Record<string, string> = {
  minimal:  'bg-muted/40 text-muted-foreground',
  medium:   'bg-primary/10 text-primary',
  detailed: 'bg-violet-500/10 text-violet-400',
}

function PresentationCard({ p }: { p: PresentationMeta }) {
  return (
    <Link
      href={`/presentation/${p.presentationId}`}
      className="group relative flex flex-col rounded-2xl border border-border bg-card/50 p-5 transition-[color,background-color,border-color,transform] duration-200 hover:border-primary/40 hover:bg-card/80 hover:-translate-y-0.5"
    >
      <div className="flex items-start justify-between mb-3.5">
        <div className="w-10 h-10 rounded-xl bg-primary/10 border border-primary/15 flex items-center justify-center text-primary group-hover:scale-105 transition-transform">
          <MonitorPlay size={18} />
        </div>
        <ArrowRight size={16} className="text-muted-foreground/30 group-hover:text-primary group-hover:translate-x-0.5 transition-[color,transform]" />
      </div>

      <h2 className="text-[14px] font-semibold text-foreground truncate group-hover:text-primary transition-colors">{p.title}</h2>
      {p.subtitle && <p className="text-[12px] text-muted-foreground mt-1 line-clamp-2 leading-relaxed">{p.subtitle}</p>}

      <div className="flex items-center gap-1.5 mt-4 pt-3.5 border-t border-border/50">
        <span className="text-[11px] bg-muted/40 text-muted-foreground px-2 py-0.5 rounded-full">
          <span className="text-foreground/90 font-medium">{p.slideCount}</span> slides
        </span>
        {p.verbosity && (
          <span className={cn('text-[11px] px-2 py-0.5 rounded-full font-medium capitalize', VERBOSITY_COLORS[p.verbosity] ?? VERBOSITY_COLORS.medium)}>
            {p.verbosity}
          </span>
        )}
        <span className="ml-auto text-[10px] font-mono text-muted-foreground/45 truncate max-w-[88px]">{p.presentationId}</span>
      </div>
    </Link>
  )
}

export default function PresentationsPage() {
  const { data: presentations, isLoading, isError, error, refetch } = useQuery<PresentationMeta[], Error>({
    queryKey: ['presentations'],
    queryFn: () => presentationsApi.list().then(r => r.data),
    staleTime: 5 * 60 * 1000,
  })

  return (
    <main className="flex-1 overflow-auto p-7">
      <div className="max-w-7xl mx-auto">
        <PageHeader
          title="Presentations"
          subtitle="AI-generated slide decks from your datasets"
          count={presentations?.length}
          countLabel="presentations"
        />

        {isLoading && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {Array.from({ length: 6 }).map((_, i) => <div key={i} className="rounded-2xl border border-border bg-card/50 p-5 h-36 animate-pulse" />)}
          </div>
        )}

        {isError && (
          <div className="flex flex-col items-center justify-center py-24 gap-3 text-center">
            <AlertCircle size={20} className="text-destructive" />
            <p className="text-sm text-muted-foreground">{(error as Error).message ?? 'Could not reach the backend.'}</p>
            <button onClick={() => refetch()}
              className="flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg border border-border text-muted-foreground hover:text-foreground transition-colors">
              <RefreshCw size={12} /> Retry
            </button>
          </div>
        )}

        {!isLoading && !isError && presentations?.length === 0 && (
          <div className="flex flex-col items-center justify-center py-24 gap-3 text-center">
            <MonitorPlay size={24} className="text-muted-foreground/30" />
            <p className="text-sm text-muted-foreground">No presentations yet</p>
            <Link href="/studio" className="text-xs text-primary hover:underline mt-1">→ Create one in the Studio</Link>
          </div>
        )}

        {presentations && presentations.length > 0 && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {presentations.map(p => <PresentationCard key={p.presentationId} p={p} />)}
          </div>
        )}
      </div>
    </main>
  )
}
