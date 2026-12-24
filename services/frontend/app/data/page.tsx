'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { Plug, RotateCcw, CheckCircle2, Sparkles, Loader2 } from 'lucide-react'
import { PageHeader } from '@/shared/components/PageHeader'
import { ConnectPanel } from './_components/ConnectPanel'
import { ModelExplorer } from './_components/ModelExplorer'
import { SemanticPrompt } from './_components/SemanticPrompt'
import { studioApi, type ConnectionConfig, type SemanticModel, type SemanticEntities } from '@/shared/utilities/connectors'
import { rememberSession } from '@/shared/utilities/workspace'

interface Connected {
  config: ConnectionConfig
  model: SemanticModel
  entities: SemanticEntities
}

export default function DataSourcesPage() {
  const router = useRouter()
  const [conn, setConn] = useState<Connected | null>(null)
  const [opening, setOpening] = useState(false)

  const openStudio = async () => {
    if (!conn) return
    setOpening(true)
    try {
      const res = await studioApi.create(conn.config)
      rememberSession(res.data.session.id)
      router.push(`/studio/chat/${res.data.session.id}`)
    } catch {
      setOpening(false)
    }
  }

  return (
    <main className="flex-1 overflow-auto p-7">
      <div className="max-w-6xl mx-auto">
        <PageHeader
          title="Data Sources"
          subtitle="Connect a warehouse or file, model it into business entities, and generate from plain language"
        />

        {!conn ? (
          <div className="max-w-2xl">
            <ConnectPanel onConnected={(config, model, entities) => setConn({ config, model, entities })} />
          </div>
        ) : (
          <div className="space-y-6">
            {/* connected banner */}
            <div className="flex items-center gap-3 rounded-xl border border-emerald-500/20 bg-emerald-500/[0.06] px-4 py-3">
              <CheckCircle2 size={18} className="text-emerald-400 shrink-0" />
              <div className="min-w-0">
                <div className="text-[13px] font-medium text-foreground">
                  Connected to <span className="text-emerald-400">{conn.model.name}</span>
                </div>
                <div className="text-[11.5px] text-muted-foreground">
                  {conn.model.entities.length} entities · {conn.entities.measures.length + conn.entities.ratios.length} metrics
                  {conn.entities.forecastable && ' · forecast-ready'}
                </div>
              </div>
              <button
                onClick={openStudio}
                disabled={opening}
                className="ml-auto flex items-center gap-1.5 text-[12px] font-medium text-white transition-opacity px-3.5 py-1.5 rounded-lg disabled:opacity-60"
                style={{ background: 'hsl(var(--primary))' }}
              >
                {opening ? <Loader2 size={13} className="animate-spin" /> : <Sparkles size={13} />}
                Open in AI Studio
              </button>
              <button
                onClick={() => setConn(null)}
                className="flex items-center gap-1.5 text-[12px] text-muted-foreground hover:text-foreground transition-colors px-3 py-1.5 rounded-lg border border-border hover:border-primary/30"
              >
                <RotateCcw size={13} /> New
              </button>
            </div>

            {/* two-column: model explorer + prompt */}
            <div className="grid grid-cols-1 xl:grid-cols-[1fr_400px] gap-6 items-start">
              <ModelExplorer model={conn.model} />
              <div className="xl:sticky xl:top-4">
                <SemanticPrompt config={conn.config} entities={conn.entities} />
              </div>
            </div>
          </div>
        )}
      </div>
    </main>
  )
}
