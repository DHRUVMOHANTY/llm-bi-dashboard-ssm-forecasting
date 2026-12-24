'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { usePathname } from 'next/navigation'
import Link from 'next/link'
import {
  ArrowDownAZ, ArrowUpAZ, Check, ChevronDown, Copy, ExternalLink, FileText, LayoutDashboard,
  Loader2, MonitorPlay, MoreHorizontal, Pencil, Search, Sparkles, Trash2, X, Zap,
} from 'lucide-react'
import { workspaceApi, type WorkspaceArtifact } from '@/shared/utilities/api'
import { cn } from '@/shared/utilities/cn'
import { Surface } from '@/shared/ui'

// ── Types ──────────────────────────────────────────────────────────────────────

type Tab = 'all' | 'dashboard' | 'presentation' | 'memo' | 'session'

const TABS: { id: Tab; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'dashboard', label: 'Dashboards' },
  { id: 'presentation', label: 'Presentations' },
  { id: 'memo', label: 'Memos' },
  { id: 'session', label: 'Sessions' },
]

type SortKey = 'latest' | 'oldest' | 'az' | 'za'

const SORT_OPTIONS: { id: SortKey; label: string }[] = [
  { id: 'latest', label: 'Latest first' },
  { id: 'oldest', label: 'Oldest first' },
  { id: 'az', label: 'Title A → Z' },
  { id: 'za', label: 'Title Z → A' },
]

function sortArtifacts(items: WorkspaceArtifact[], sort: SortKey): WorkspaceArtifact[] {
  const withTime = items.map(a => ({
    a, t: a.meta.updatedAt ? Date.parse(String(a.meta.updatedAt)) : NaN,
  }))
  const sorted = [...withTime]
  if (sort === 'az' || sort === 'za') {
    sorted.sort((x, y) => x.a.title.localeCompare(y.a.title))
    if (sort === 'za') sorted.reverse()
  } else {
    // Items with no timestamp sort last regardless of direction, rather than colliding at epoch 0.
    sorted.sort((x, y) => {
      if (Number.isNaN(x.t) && Number.isNaN(y.t)) return 0
      if (Number.isNaN(x.t)) return 1
      if (Number.isNaN(y.t)) return -1
      return sort === 'latest' ? y.t - x.t : x.t - y.t
    })
  }
  return sorted.map(({ a }) => a)
}

const TYPE_ICON: Record<string, React.ElementType> = {
  dashboard: LayoutDashboard, presentation: MonitorPlay, memo: FileText, session: Sparkles,
}

// DS V4 — restrained, type-differentiated icon chips: a low-chroma tint of the type's hue
// with the icon in that solid hue. Replaces the saturated gradient squares (the identical-grid
// "stitched from parts" tell) so each card reads by type without the SaaS-gradient monoculture.
const TYPE_TINT: Record<string, { bg: string; fg: string }> = {
  dashboard: { bg: 'rgba(12,91,82,0.10)', fg: '#0C5B52' },
  presentation: { bg: 'rgba(2,132,199,0.10)', fg: '#0284c7' },
  memo: { bg: 'rgba(180,83,9,0.12)', fg: '#b45309' },
  session: { bg: 'rgba(124,58,237,0.10)', fg: '#7c3aed' },
}

// ── Helpers ────────────────────────────────────────────────────────────────────

function _metaChip(artifact: WorkspaceArtifact): string | null {
  const m = artifact.meta
  if (artifact.type === 'dashboard' && m.widgetCount != null) return `${m.widgetCount} widgets`
  if (artifact.type === 'presentation' && m.slideCount != null) return `${m.slideCount} slides`
  if (artifact.type === 'memo' && m.archetype) return String(m.archetype).replace(/_/g, ' ')
  if (artifact.type === 'session' && m.turns != null) return `${m.turns} turn${m.turns !== 1 ? 's' : ''}`
  return null
}

// Aurora: verbosity is metadata, not a status — no chip rainbow. One monochrome ink
// treatment; the level is carried by the word, not by a hue (X5).
const META_CHIP = 'text-[10.5px] bg-muted/30 text-muted-foreground px-2 py-0.5 rounded-full'

// ── Confirmation Modal ─────────────────────────────────────────────────────────

function ConfirmModal({
  title, body, onConfirm, onCancel, busy,
}: { title: string; body: string; onConfirm(): void; onCancel(): void; busy: boolean }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm">
      <div className="bg-card border border-border rounded-2xl shadow-2xl p-6 w-[380px] space-y-4">
        <div className="flex items-start gap-3">
          <div className="w-9 h-9 rounded-xl bg-destructive/10 flex items-center justify-center shrink-0">
            <Trash2 size={16} className="text-destructive" />
          </div>
          <div>
            <h3 className="text-[14px] font-semibold text-foreground">{title}</h3>
            <p className="text-[12px] text-muted-foreground mt-1 leading-relaxed">{body}</p>
          </div>
        </div>
        <div className="flex justify-end gap-2 pt-1">
          <button onClick={onCancel} disabled={busy}
            className="px-3 py-1.5 text-[12px] rounded-lg border border-border text-muted-foreground hover:text-foreground transition-colors disabled:opacity-40">
            Cancel
          </button>
          <button onClick={onConfirm} disabled={busy}
            className="flex items-center gap-1.5 px-3 py-1.5 text-[12px] rounded-lg bg-destructive text-destructive-foreground hover:bg-destructive/90 transition-colors disabled:opacity-40">
            {busy ? <Loader2 size={11} className="animate-spin" /> : <Trash2 size={11} />}
            Delete
          </button>
        </div>
      </div>
    </div>
  )
}

// ── Actions Dropdown ───────────────────────────────────────────────────────────

function ActionsMenu({
  artifact, onRename, onDuplicate, onDelete,
}: {
  artifact: WorkspaceArtifact
  onRename(): void
  onDuplicate(): void
  onDelete(): void
}) {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const close = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false) }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [open])

  return (
    <div ref={ref} className="relative" onClick={e => e.preventDefault()}>
      <button onClick={() => setOpen(o => !o)}
        className="w-7 h-7 rounded-lg flex items-center justify-center text-muted-foreground/60 hover:text-foreground hover:bg-muted/50 transition-colors">
        <MoreHorizontal size={14} />
      </button>
      {open && (
        <div className="absolute right-0 top-8 z-20 w-44 rounded-xl border border-border bg-card shadow-lg py-1.5 text-[12.5px]">
          {artifact.type !== 'session' && (
            <>
              <button onClick={() => { setOpen(false); onRename() }}
                className="w-full flex items-center gap-2 px-3 py-1.5 text-muted-foreground hover:text-foreground hover:bg-muted/40 transition-colors">
                <Pencil size={12} /> Rename
              </button>
              <button onClick={() => { setOpen(false); onDuplicate() }}
                className="w-full flex items-center gap-2 px-3 py-1.5 text-muted-foreground hover:text-foreground hover:bg-muted/40 transition-colors">
                <Copy size={12} /> Duplicate
              </button>
              <div className="my-1 border-t border-border/50" />
            </>
          )}
          <button onClick={() => { setOpen(false); onDelete() }}
            className="w-full flex items-center gap-2 px-3 py-1.5 text-destructive hover:bg-destructive/10 transition-colors">
            <Trash2 size={12} /> Delete
          </button>
        </div>
      )}
    </div>
  )
}

// ── Artifact Card ──────────────────────────────────────────────────────────────

function ArtifactCard({
  artifact,
  onDeleted,
  onDuplicated,
}: {
  artifact: WorkspaceArtifact
  onDeleted(id: string): void
  onDuplicated(newArtifact: WorkspaceArtifact): void
}) {
  const Icon = TYPE_ICON[artifact.type] ?? LayoutDashboard
  const chip = _metaChip(artifact)

  const [renaming, setRenaming] = useState(false)
  const [renameVal, setRenameVal] = useState(artifact.title)
  const [renameBusy, setRenameBusy] = useState(false)
  const [displayTitle, setDisplayTitle] = useState(artifact.title)

  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleteBusy, setDeleteBusy] = useState(false)
  const [dupBusy, setDupBusy] = useState(false)

  const commitRename = useCallback(async () => {
    const t = renameVal.trim()
    if (!t || t === displayTitle) { setRenaming(false); return }
    setRenameBusy(true)
    try {
      if (artifact.type === 'dashboard') await workspaceApi.renameDashboard(artifact.id, t)
      else if (artifact.type === 'presentation') await workspaceApi.renamePresentation(artifact.id, t)
      else if (artifact.type === 'memo') await workspaceApi.renameMemo(artifact.id, t)
      setDisplayTitle(t)
    } finally {
      setRenameBusy(false); setRenaming(false)
    }
  }, [artifact, renameVal, displayTitle])

  const handleDelete = useCallback(async () => {
    setDeleteBusy(true)
    try {
      if (artifact.type === 'dashboard') await workspaceApi.deleteDashboard(artifact.id)
      else if (artifact.type === 'presentation') await workspaceApi.deletePresentation(artifact.id)
      else if (artifact.type === 'memo') await workspaceApi.deleteMemo(artifact.id)
      else await workspaceApi.deleteSession(artifact.id)
      onDeleted(artifact.id)
    } finally {
      setDeleteBusy(false); setConfirmDelete(false)
    }
  }, [artifact, onDeleted])

  const handleDuplicate = useCallback(async () => {
    setDupBusy(true)
    try {
      let res: { id: string; title: string; route: string } | null = null
      if (artifact.type === 'dashboard') {
        const r = await workspaceApi.duplicateDashboard(artifact.id)
        res = { id: r.data.dashboardId, title: r.data.title, route: `/dashboard/${r.data.dashboardId}` }
      } else if (artifact.type === 'presentation') {
        const r = await workspaceApi.duplicatePresentation(artifact.id)
        res = { id: r.data.presentationId, title: r.data.title, route: `/presentation/${r.data.presentationId}` }
      } else if (artifact.type === 'memo') {
        const r = await workspaceApi.duplicateMemo(artifact.id)
        res = { id: r.data.memoId, title: r.data.title, route: `/memo/${r.data.memoId}` }
      }
      if (res) {
        onDuplicated({ ...artifact, id: res.id, title: res.title, route: res.route })
      }
    } finally {
      setDupBusy(false)
    }
  }, [artifact, onDuplicated])

  return (
    <>
      {confirmDelete && (
        <ConfirmModal
          title={`Delete "${displayTitle}"?`}
          body="This cannot be undone."
          onConfirm={handleDelete}
          onCancel={() => setConfirmDelete(false)}
          busy={deleteBusy}
        />
      )}

      <Surface interactive className={cn(
        'relative flex flex-col p-5',
        deleteBusy && 'opacity-40 pointer-events-none'
      )}>
        {/* header */}
        <div className="flex items-start justify-between mb-3.5">
          <div className="w-10 h-10 rounded-xl flex items-center justify-center shrink-0"
            style={{ background: (TYPE_TINT[artifact.type] ?? TYPE_TINT.dashboard).bg }}>
            <Icon size={17} style={{ color: (TYPE_TINT[artifact.type] ?? TYPE_TINT.dashboard).fg }} />
          </div>
          <div className="flex items-center gap-1">
            {dupBusy && <Loader2 size={12} className="animate-spin text-muted-foreground" />}
            <ActionsMenu
              artifact={artifact}
              onRename={() => { setRenameVal(displayTitle); setRenaming(true) }}
              onDuplicate={handleDuplicate}
              onDelete={() => setConfirmDelete(true)}
            />
          </div>
        </div>

        {/* title — inline rename */}
        {renaming ? (
          <div className="flex items-center gap-1.5 mb-0.5">
            <input
              autoFocus
              value={renameVal}
              onChange={e => setRenameVal(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') commitRename(); if (e.key === 'Escape') setRenaming(false) }}
              className="flex-1 text-[13.5px] font-semibold bg-muted/40 border border-primary/40 rounded-lg px-2 py-0.5 focus:outline-none focus:ring-1 focus:ring-primary/60"
            />
            <button onClick={commitRename} disabled={renameBusy}
              className="text-emerald-500 hover:text-emerald-400 disabled:opacity-40">
              {renameBusy ? <Loader2 size={13} className="animate-spin" /> : <Check size={13} />}
            </button>
            <button onClick={() => setRenaming(false)} className="text-muted-foreground hover:text-foreground">
              <X size={13} />
            </button>
          </div>
        ) : (
          <h2 className="text-[13.5px] font-semibold text-foreground truncate">{displayTitle}</h2>
        )}

        {artifact.description && !renaming && (
          <p className="text-[11.5px] text-muted-foreground mt-1 line-clamp-2 leading-relaxed">{artifact.description}</p>
        )}

        {/* meta — the type is already carried by the icon tint, so it isn't repeated here.
            One monochrome row: what it is (count) and how detailed (verbosity). */}
        <div className="flex flex-wrap items-center gap-1.5 mt-4 pt-3.5 border-t border-border/50">
          {chip && (
            <span className={cn(META_CHIP, 'tabular-nums')}>{chip}</span>
          )}
          {artifact.verbosity && (
            <span className={cn(META_CHIP, 'capitalize')}>{artifact.verbosity}</span>
          )}
          <Link href={artifact.route} className="ml-auto flex items-center gap-1 text-[11px] text-primary hover:text-primary/80 transition-colors">
            Open <ExternalLink size={10} />
          </Link>
        </div>
      </Surface>
    </>
  )
}

// ── Sort Dropdown ──────────────────────────────────────────────────────────────

function SortMenu({ value, onChange }: { value: SortKey; onChange(v: SortKey): void }) {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  const current = SORT_OPTIONS.find(o => o.id === value) ?? SORT_OPTIONS[0]
  const Icon = value === 'za' ? ArrowUpAZ : ArrowDownAZ

  useEffect(() => {
    if (!open) return
    const close = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false) }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [open])

  return (
    <div ref={ref} className="relative">
      <button onClick={() => setOpen(o => !o)}
        className="flex items-center gap-1.5 px-3 py-1.5 text-[12px] rounded-xl border border-border text-muted-foreground hover:text-foreground hover:bg-muted/40 transition-colors">
        <Icon size={13} />
        {current.label}
        <ChevronDown size={12} className={cn('transition-transform', open && 'rotate-180')} />
      </button>
      {open && (
        <div className="absolute right-0 top-9 z-20 w-40 rounded-xl border border-border bg-card shadow-lg py-1.5 text-[12.5px]">
          {SORT_OPTIONS.map(o => (
            <button
              key={o.id}
              onClick={() => { onChange(o.id); setOpen(false) }}
              className={cn(
                'w-full flex items-center justify-between px-3 py-1.5 transition-colors',
                o.id === value ? 'text-primary font-medium' : 'text-muted-foreground hover:text-foreground hover:bg-muted/40',
              )}
            >
              {o.label}
              {o.id === value && <Check size={12} />}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

// ── Main Page ──────────────────────────────────────────────────────────────────

export default function WorkspacePage() {
  const pathname = usePathname()
  const [tab, setTab] = useState<Tab>('all')
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState<SortKey>('latest')
  const [allArtifacts, setAllArtifacts] = useState<WorkspaceArtifact[]>([])
  const [loading, setLoading] = useState(true)
  const [cleanupBusy, setCleanupBusy] = useState(false)
  const [cleanupMsg, setCleanupMsg] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const r = await workspaceApi.artifacts()
      setAllArtifacts(r.data.artifacts)
    } finally {
      setLoading(false)
    }
  }, [])

  // Refetch on every navigation to /workspace so newly generated artifacts appear.
  useEffect(() => { load() }, [pathname])

  // Hide empty junk sessions (0 turns, nothing produced) — the studio's debris, not artifacts
  // worth surfacing. Everything non-session, and any session that actually has a conversation,
  // stays. Applied before tab counts so the numbers match what's shown.
  const surfaced = allArtifacts.filter(
    a => !(a.type === 'session' && ((a.meta?.turns ?? 0) as number) === 0),
  )

  // Derived view — filter by tab + search, then sort
  const filtered = surfaced.filter(a => {
    if (tab !== 'all' && a.type !== tab) return false
    if (search) {
      const q = search.toLowerCase()
      return a.title.toLowerCase().includes(q) || (a.description ?? '').toLowerCase().includes(q)
    }
    return true
  })
  const visible = sortArtifacts(filtered, sort)

  // Tab counts
  const counts: Record<Tab, number> = {
    all: surfaced.length,
    dashboard: surfaced.filter(a => a.type === 'dashboard').length,
    presentation: surfaced.filter(a => a.type === 'presentation').length,
    memo: surfaced.filter(a => a.type === 'memo').length,
    session: surfaced.filter(a => a.type === 'session').length,
  }

  const handleDeleted = useCallback((id: string) => {
    setAllArtifacts(prev => prev.filter(a => a.id !== id))
  }, [])

  const handleDuplicated = useCallback((newArtifact: WorkspaceArtifact) => {
    setAllArtifacts(prev => [newArtifact, ...prev])
  }, [])

  const runCleanup = useCallback(async () => {
    setCleanupBusy(true); setCleanupMsg(null)
    try {
      const r = await workspaceApi.cleanup()
      const n = r.data.total_removed
      setCleanupMsg(n > 0 ? `Removed ${n} item${n !== 1 ? 's' : ''}` : 'Nothing to clean up')
      if (n > 0) await load()
    } finally {
      setCleanupBusy(false)
      setTimeout(() => setCleanupMsg(null), 3000)
    }
  }, [load])

  return (
    <main className="flex-1 overflow-auto">
      {/* Header — solid hairline-separated band (Aurora: no decorative glass). */}
      <div className="border-b border-border/60 bg-card/30 px-8 py-6">
        <div className="max-w-7xl mx-auto">
          <div className="flex items-center justify-between gap-4 mb-5">
            <div>
              <h1 className="text-[22px] font-bold text-foreground tracking-tight">Workspace</h1>
              <p className="text-[13px] text-muted-foreground mt-0.5">
                <span className="tabular-nums">{surfaced.length}</span> artifact{surfaced.length !== 1 ? 's' : ''} across all surfaces
              </p>
            </div>
            <div className="flex items-center gap-2">
              {cleanupMsg && (
                <span className="text-[11.5px] text-emerald-500 flex items-center gap-1">
                  <Check size={12} />{cleanupMsg}
                </span>
              )}
              <SortMenu value={sort} onChange={setSort} />
              <button onClick={runCleanup} disabled={cleanupBusy}
                className="flex items-center gap-1.5 px-3 py-1.5 text-[12px] rounded-xl border border-border text-muted-foreground hover:text-foreground hover:bg-muted/40 transition-colors disabled:opacity-40">
                {cleanupBusy ? <Loader2 size={12} className="animate-spin" /> : <Zap size={12} />}
                Clean up
              </button>
            </div>
          </div>

          {/* Search */}
          <div className="relative">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground/60" />
            <input
              value={search}
              onChange={e => setSearch(e.target.value)}
              placeholder="Search by title or description…"
              className="w-full pl-9 pr-4 py-2 text-[13px] bg-muted/30 border border-border rounded-xl focus:outline-none focus:ring-1 focus:ring-primary/40 placeholder:text-muted-foreground/50"
            />
            {search && (
              <button onClick={() => setSearch('')}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground/60 hover:text-foreground">
                <X size={13} />
              </button>
            )}
          </div>

          {/* Tabs */}
          <div className="flex gap-1 mt-4">
            {TABS.map(t => (
              <button key={t.id} onClick={() => setTab(t.id)}
                className={cn(
                  'flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[12.5px] transition-colors',
                  tab === t.id
                    ? 'bg-primary/[0.09] text-primary font-medium'
                    : 'text-muted-foreground hover:text-foreground hover:bg-muted/40'
                )}>
                {t.label}
                <span className={cn(
                  'text-[10px] px-1.5 py-0.5 rounded-full font-medium tabular-nums',
                  tab === t.id ? 'bg-primary/15 text-primary' : 'bg-muted/50 text-muted-foreground'
                )}>
                  {counts[t.id]}
                </span>
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Content */}
      <div className="max-w-7xl mx-auto px-8 py-6">
        {loading && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="rounded-xl border border-border bg-card/50 h-36 animate-pulse" />
            ))}
          </div>
        )}

        {!loading && visible.length === 0 && (
          <div className="flex flex-col items-center justify-center py-24 gap-3 text-center">
            <LayoutDashboard size={28} className="text-muted-foreground/30" />
            <p className="text-[13px] text-muted-foreground">
              {search ? `No ${tab === 'all' ? 'artifacts' : tab + 's'} match "${search}"` : 'Nothing here yet'}
            </p>
            {!search && (
              <Link href="/studio" className="text-[12px] text-primary hover:underline">
                → Generate something in the AI Workspace
              </Link>
            )}
          </div>
        )}

        {!loading && visible.length > 0 && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {visible.map(a => (
              <ArtifactCard
                key={a.id}
                artifact={a}
                onDeleted={handleDeleted}
                onDuplicated={handleDuplicated}
              />
            ))}
          </div>
        )}
      </div>
    </main>
  )
}
