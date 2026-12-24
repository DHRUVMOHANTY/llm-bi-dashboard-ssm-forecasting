'use client'

import { useState, useEffect } from 'react'
import { Plug, Loader2, CheckCircle2, AlertCircle, Database, FileText, Clock, X } from 'lucide-react'
import { cn } from '@/shared/utilities/cn'
import {
  connectorsApi, type ConnectionConfig, type SourceKind,
  type SemanticModel, type SemanticEntities,
} from '@/shared/utilities/connectors'
import { savedConnections, type SavedConnection } from '@/shared/utilities/savedConnections'

const KINDS: { id: SourceKind; label: string; needsCreds: boolean }[] = [
  { id: 'sqlite', label: 'SQLite', needsCreds: false },
  { id: 'csv', label: 'CSV file', needsCreds: false },
  { id: 'excel', label: 'Excel file', needsCreds: false },
  { id: 'postgresql', label: 'PostgreSQL', needsCreds: true },
  { id: 'mysql', label: 'MySQL', needsCreds: true },
  { id: 'redshift', label: 'Redshift', needsCreds: true },
  { id: 'snowflake', label: 'Snowflake', needsCreds: true },
  { id: 'bigquery', label: 'BigQuery', needsCreds: true },
]

const FILE_KINDS: SourceKind[] = ['csv', 'excel']

interface Props {
  onConnected: (config: ConnectionConfig, model: SemanticModel, entities: SemanticEntities) => void
}

export function ConnectPanel({ onConnected }: Props) {
  const [kind, setKind] = useState<SourceKind>('sqlite')
  const [fields, setFields] = useState<Record<string, string>>({})
  const [status, setStatus] = useState<'idle' | 'testing' | 'error'>('idle')
  const [error, setError] = useState<string | null>(null)
  const [recents, setRecents] = useState<SavedConnection[]>([])

  useEffect(() => { setRecents(savedConnections.list()) }, [])

  const set = (k: string, v: string) => setFields((f) => ({ ...f, [k]: v }))

  const connectWith = async (config: ConnectionConfig) => {
    setStatus('testing'); setError(null)
    try {
      const t = await connectorsApi.test(config)
      if (!t.data.ok) { setStatus('error'); setError(t.data.error ?? 'Connection failed'); return }
      const [model, entities] = await Promise.all([
        connectorsApi.model(config), connectorsApi.entities(config),
      ])
      savedConnections.save(config)
      onConnected(config, model.data, entities.data)
      setStatus('idle')
    } catch (e: any) {
      setStatus('error')
      setError(e?.response?.data?.detail ?? e?.message ?? 'Could not connect')
    }
  }

  const loadRecent = (s: SavedConnection) => {
    setKind(s.config.kind)
    setFields({
      display_name: s.config.display_name ?? '', file_path: s.config.file_path ?? '',
      database: s.config.database ?? '', host: s.config.host ?? '',
      port: s.config.port ? String(s.config.port) : '', username: s.config.username ?? '',
    })
    // file/sqlite sources have no secret → connect immediately; SQL re-prompts for password.
    if (s.config.file_path || s.config.kind === 'sqlite') void connectWith(s.config)
  }

  const removeRecent = (e: React.MouseEvent, id: string) => {
    e.stopPropagation()
    savedConnections.remove(id); setRecents(savedConnections.list())
  }

  const buildConfig = (): ConnectionConfig => {
    const c: ConnectionConfig = { kind, display_name: fields.display_name || null }
    if (FILE_KINDS.includes(kind)) c.file_path = fields.file_path || null
    else if (kind === 'sqlite') c.database = fields.database || null
    else {
      c.host = fields.host || null
      c.port = fields.port ? Number(fields.port) : null
      c.database = fields.database || null
      c.username = fields.username || null
      c.password = fields.password || null
    }
    return c
  }

  const connect = () => connectWith(buildConfig())

  const isFile = FILE_KINDS.includes(kind)
  const isSqlite = kind === 'sqlite'

  return (
    <div className="rounded-2xl border border-border bg-card/50 p-6">
      <div className="flex items-center gap-2.5 mb-5">
        <div className="w-9 h-9 rounded-xl bg-primary/10 border border-primary/15 flex items-center justify-center text-primary">
          <Plug size={17} />
        </div>
        <div>
          <h2 className="text-[15px] font-semibold text-foreground">Connect a data source</h2>
          <p className="text-[12px] text-muted-foreground">Warehouse or file — modeled into business entities</p>
        </div>
      </div>

      {/* recent connections */}
      {recents.length > 0 && (
        <div className="mb-5">
          <div className="flex items-center gap-1.5 mb-2 text-[10.5px] font-semibold text-muted-foreground/60 uppercase tracking-wide">
            <Clock size={11} /> Recent
          </div>
          <div className="flex flex-wrap gap-1.5">
            {recents.map((s) => {
              const Icon = FILE_KINDS.includes(s.config.kind) ? FileText : Database
              return (
                <button key={s.id} onClick={() => loadRecent(s)}
                  className="group inline-flex items-center gap-1.5 pl-2 pr-1 py-1 rounded-lg border border-border bg-card/40 text-[12px] text-foreground/90 hover:border-primary/40 hover:bg-card/70 transition-colors">
                  <Icon size={12} className="text-muted-foreground" />
                  <span className="truncate max-w-[160px]">{s.label}</span>
                  <span onClick={(e) => removeRecent(e, s.id)}
                    className="ml-0.5 p-0.5 rounded text-muted-foreground/40 hover:text-destructive hover:bg-destructive/10">
                    <X size={11} />
                  </span>
                </button>
              )
            })}
          </div>
        </div>
      )}

      {/* kind grid */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mb-5">
        {KINDS.map((k) => {
          const active = kind === k.id
          const Icon = FILE_KINDS.includes(k.id) ? FileText : Database
          return (
            <button
              key={k.id}
              onClick={() => { setKind(k.id); setStatus('idle'); setError(null) }}
              className={cn(
                'flex items-center gap-2 px-3 py-2.5 rounded-xl border text-[12.5px] transition-colors',
                active
                  ? 'border-primary/50 bg-primary/10 text-foreground'
                  : 'border-border bg-card/40 text-muted-foreground hover:border-primary/30 hover:text-foreground',
              )}
            >
              <Icon size={14} className={active ? 'text-primary' : ''} />
              <span className="truncate">{k.label}</span>
            </button>
          )
        })}
      </div>

      {/* dynamic fields */}
      <div className="space-y-3">
        {isFile && (
          <Field label="File path (on the backend)" placeholder="/tmp/sales.csv"
                 value={fields.file_path ?? ''} onChange={(v) => set('file_path', v)} />
        )}
        {isSqlite && (
          <Field label="Database file path" placeholder="/tmp/analytics.db"
                 value={fields.database ?? ''} onChange={(v) => set('database', v)} />
        )}
        {!isFile && !isSqlite && (
          <>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Host" placeholder="db.internal" value={fields.host ?? ''} onChange={(v) => set('host', v)} />
              <Field label="Port" placeholder="5432" value={fields.port ?? ''} onChange={(v) => set('port', v)} />
            </div>
            <Field label="Database" placeholder="analytics" value={fields.database ?? ''} onChange={(v) => set('database', v)} />
            <div className="grid grid-cols-2 gap-3">
              <Field label="Username" placeholder="reader" value={fields.username ?? ''} onChange={(v) => set('username', v)} />
              <Field label="Password" type="password" placeholder="••••••••" value={fields.password ?? ''} onChange={(v) => set('password', v)} />
            </div>
          </>
        )}
        <Field label="Display name (optional)" placeholder="Production warehouse"
               value={fields.display_name ?? ''} onChange={(v) => set('display_name', v)} />
      </div>

      {error && (
        <div className="mt-4 flex items-start gap-2 text-[12px] text-destructive bg-destructive/10 px-3 py-2.5 rounded-lg border border-destructive/20">
          <AlertCircle size={14} className="mt-0.5 shrink-0" /> <span>{error}</span>
        </div>
      )}

      <button
        onClick={connect}
        disabled={status === 'testing'}
        className="mt-5 w-full flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-[13px] font-medium text-white transition-opacity disabled:opacity-60"
        style={{ background: 'hsl(var(--primary))' }}
      >
        {status === 'testing'
          ? <><Loader2 size={15} className="animate-spin" /> Connecting & modeling…</>
          : <><CheckCircle2 size={15} /> Connect & build semantic model</>}
      </button>
    </div>
  )
}

function Field({ label, value, onChange, placeholder, type = 'text' }: {
  label: string; value: string; onChange: (v: string) => void; placeholder?: string; type?: string
}) {
  return (
    <label className="block">
      <span className="text-[11px] font-medium text-muted-foreground/80 uppercase tracking-wide">{label}</span>
      <input
        type={type} value={value} placeholder={placeholder}
        onChange={(e) => onChange(e.target.value)}
        className="mt-1 w-full rounded-lg border border-border bg-background/60 px-3 py-2 text-[13px] text-foreground placeholder:text-muted-foreground/40 outline-none transition-colors focus:border-primary/50"
      />
    </label>
  )
}
