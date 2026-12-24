'use client'

// ── Communication Studio · version timeline (dark) ────────────────────────────────
import { History, RotateCcw, MonitorPlay, LayoutDashboard, FileText, Trash2 } from 'lucide-react'
import { useGenerationMemory, type GenVersion, type PlanSummary } from './generationMemory'
import { ARCHETYPE_ACCENT } from './constants'

function timeAgo(ts: number): string {
  const s = Math.floor((Date.now() - ts) / 1000)
  if (s < 60) return 'just now'
  if (s < 3600) return `${Math.floor(s / 60)}m ago`
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`
  return `${Math.floor(s / 86400)}d ago`
}

function diff(newer: PlanSummary, older: PlanSummary): string[] {
  const out: string[] = []
  const fields: [keyof PlanSummary, string][] = [
    ['surface', 'surface'], ['audience', 'audience'], ['archetype', 'story'], ['density', 'density'], ['theme', 'theme'],
  ]
  for (const [k, label] of fields) {
    const a = String(older[k] ?? 'auto'), b = String(newer[k] ?? 'auto')
    if (a !== b) out.push(`${label}: ${a.replace('_', ' ')} → ${b.replace('_', ' ')}`)
  }
  return out
}

export function VersionHistory({ datasetId, currentId, onRestore }: {
  datasetId: string | null; currentId: string | null; onRestore: (v: GenVersion) => void
}) {
  const versions = useGenerationMemory((s) => (datasetId ? s.versions[datasetId] : undefined)) ?? []
  const clear = useGenerationMemory((s) => s.clear)
  if (!datasetId || versions.length === 0) return null

  return (
    <div>
      <div className="flex items-center gap-1.5 mb-2">
        <History size={12} className="text-primary" />
        <span className="text-[10px] font-semibold text-muted-foreground/60 uppercase tracking-widest">Versions</span>
        <span className="text-[10px] text-muted-foreground/50 font-mono">{versions.length}</span>
        <button onClick={() => clear(datasetId)} title="Clear history" className="ml-auto text-muted-foreground/50 hover:text-foreground"><Trash2 size={11} /></button>
      </div>
      <div className="space-y-1.5">
        {versions.map((v, i) => {
          const older = versions[i + 1]
          const changes = older ? diff(v.summary, older.summary) : []
          const current = v.versionId === currentId
          const accent = v.summary.archetype ? ARCHETYPE_ACCENT[v.summary.archetype] : '#818cf8'
          const SurfIcon = v.summary.surface === 'dashboard' ? LayoutDashboard : v.summary.surface === 'memo' ? FileText : MonitorPlay
          return (
            <button key={v.versionId} onClick={() => onRestore(v)}
              className={`w-full text-left p-2 rounded-xl border transition-all group ${current ? 'border-primary/50 bg-primary/[0.08]' : 'border-border/60 hover:border-border bg-card/30'}`}>
              <div className="flex items-center gap-1.5 mb-1">
                <SurfIcon size={11} style={{ color: accent }} className="shrink-0" />
                <span className="text-[11px] font-medium text-foreground/85 truncate flex-1">{v.summary.audience} · {(v.summary.archetype ?? 'auto').replace('_', ' ')}</span>
                {current ? <span className="text-[8.5px] px-1.5 py-px rounded-full bg-primary/20 text-primary">current</span>
                  : <RotateCcw size={10} className="text-muted-foreground/40 group-hover:text-primary shrink-0" />}
              </div>
              <div className="flex items-center gap-1 flex-wrap">
                <Tag>{v.summary.density}</Tag>
                {v.summary.theme && <Tag>{v.summary.theme.replace('_', ' ')}</Tag>}
                <span className="text-[9.5px] text-muted-foreground/45 ml-auto">{timeAgo(v.createdAt)}</span>
              </div>
              {changes.length > 0 && <div className="mt-1 text-[9.5px] text-muted-foreground/60 leading-snug">{changes.slice(0, 2).join(' · ')}</div>}
            </button>
          )
        })}
      </div>
    </div>
  )
}

function Tag({ children }: { children: React.ReactNode }) {
  return <span className="text-[9.5px] px-1.5 py-0.5 rounded bg-muted/40 text-muted-foreground">{children}</span>
}
