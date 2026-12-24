'use client'

import Link from 'next/link'
import { LayoutDashboard, AlertTriangle, RefreshCw, ArrowRight } from 'lucide-react'
import { useDashboards } from '@/shared/hooks/useDashboard'
import { PageHeader } from '@/shared/components/PageHeader'

function CardSkeleton() {
  return (
    <div className="rounded-2xl border border-border bg-card/50 p-5 space-y-3 animate-pulse">
      <div className="w-10 h-10 rounded-xl bg-muted/40" />
      <div className="h-3.5 w-40 rounded bg-muted/40" />
      <div className="h-2.5 w-56 rounded bg-muted/30" />
      <div className="flex gap-1.5 mt-2">
        <div className="h-4 w-14 rounded-full bg-muted/30" />
        <div className="h-4 w-16 rounded-full bg-muted/30" />
      </div>
    </div>
  )
}

export default function DashboardListPage() {
  const { data: dashboards, isLoading, isError, error, refetch } = useDashboards()

  return (
    <main className="flex-1 overflow-auto p-7">
      <div className="max-w-7xl mx-auto">
        <PageHeader
          title="Dashboards"
          subtitle="AI-generated business intelligence dashboards"
          count={dashboards?.length}
          countLabel="dashboards"
        />

        {isLoading && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {Array.from({ length: 6 }).map((_, i) => <CardSkeleton key={i} />)}
          </div>
        )}

        {isError && (
          <div className="flex flex-col items-center justify-center py-24 gap-3 text-center">
            <AlertTriangle size={20} className="text-destructive" />
            <p className="text-sm text-muted-foreground">{(error as Error).message ?? 'Could not reach the backend.'}</p>
            <button onClick={() => refetch()}
              className="flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg border border-border bg-card/60 text-muted-foreground hover:text-foreground transition-colors">
              <RefreshCw size={12} /> Retry
            </button>
          </div>
        )}

        {dashboards && dashboards.length === 0 && (
          <div className="flex flex-col items-center justify-center py-24 gap-3 text-center">
            <LayoutDashboard size={24} className="text-muted-foreground/40" />
            <p className="text-sm text-muted-foreground">No dashboards yet.</p>
            <p className="text-xs text-muted-foreground/60">Generate one from the Studio, or add JSON to <code className="font-mono">backend/data/dashboards/</code>.</p>
          </div>
        )}

        {dashboards && dashboards.length > 0 && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {dashboards.map((d) => (
              <Link
                key={d.dashboardId}
                href={`/dashboard/${d.dashboardId}`}
                className="group relative flex flex-col rounded-2xl border border-border bg-card p-5 transition-[border-color,box-shadow,transform] duration-200 ease-out hover:border-primary/40 hover:shadow-e2 hover:-translate-y-0.5 active:translate-y-0 active:shadow-e1"
                style={{ boxShadow: '0 1px 0 hsl(var(--border)/0.5)' }}
              >
                <div className="flex items-start justify-between mb-3.5">
                  <div className="w-10 h-10 rounded-xl bg-primary/10 border border-primary/15 flex items-center justify-center text-primary group-hover:scale-105 transition-transform">
                    <LayoutDashboard size={18} />
                  </div>
                  <ArrowRight size={16} className="text-muted-foreground/30 group-hover:text-primary group-hover:translate-x-0.5 transition-[color,transform]" />
                </div>

                <h2 className="text-[14px] font-semibold text-foreground truncate group-hover:text-primary transition-colors">
                  {d.title}
                </h2>
                {d.description && (
                  <p className="text-[12px] text-muted-foreground mt-1 line-clamp-2 leading-relaxed">{d.description}</p>
                )}

                <div className="flex flex-wrap gap-1.5 mt-4 pt-3.5 border-t border-border/50">
                  <span className="text-[11px] bg-muted/40 text-muted-foreground px-2 py-0.5 rounded-full">{d.widgetCount} widgets</span>
                  {d.industry && <span className="text-[11px] bg-primary/10 text-primary px-2 py-0.5 rounded-full">{d.industry}</span>}
                  {d.verbosity && <span className="text-[11px] bg-muted text-muted-foreground px-2 py-0.5 rounded-full capitalize">{d.verbosity}</span>}
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </main>
  )
}
