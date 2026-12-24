'use client'

import { useParams } from 'next/navigation'
import { useEffect, useRef, useState, useCallback } from 'react'
import Link from 'next/link'
import { CheckCircle2, Loader2, Plug, Sparkles, Database, RotateCcw } from 'lucide-react'
import { studioApi, type StudioSessionState, type RecommendationPanelData } from '@/shared/utilities/connectors'
import { rememberSession } from '@/shared/utilities/workspace'
import { StudioThread } from './_components/StudioThread'
import { StudioComposer } from './_components/StudioComposer'
import { StudioCanvas } from './_components/StudioCanvas'

export default function StudioChatPage() {
  const { id } = useParams<{ id: string }>()
  // Read the optional first-turn prompt (?q=…) from the URL without useSearchParams, which
  // would otherwise require a Suspense boundary and can break production builds.
  const [initialPrompt, setInitialPrompt] = useState<string | null>(null)
  useEffect(() => {
    const q = new URLSearchParams(window.location.search).get('q')
    if (q) setInitialPrompt(q)
  }, [])
  const [session, setSession] = useState<StudioSessionState | null>(null)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [pendingUser, setPendingUser] = useState<string | null>(null)
  const [notFound, setNotFound] = useState(false)
  const [saveState, setSaveState] = useState<'idle' | 'saving' | 'saved'>('idle')
  const savedTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const autoSent = useRef(false)
  // Smart KPI Recommendation Panel data — fetched ONCE per session id and shared by the
  // canvas (pre-first-turn panel) and the composer (grouped chips), so opening a workspace
  // never triggers this intelligence build twice.
  const [recommendations, setRecommendations] = useState<RecommendationPanelData | null>(null)
  const [recommendationsLoading, setRecommendationsLoading] = useState(true)

  const refresh = useCallback(async () => {
    try { setSession((await studioApi.get(id)).data.session) }
    catch { setNotFound(true) }
  }, [id])

  useEffect(() => {
    if (!id) return
    let live = true
    setRecommendationsLoading(true)
    studioApi.recommendations(id)
      .then((r) => { if (live) setRecommendations(r.data) })
      .catch(() => { if (live) setRecommendations(null) })
      .finally(() => { if (live) setRecommendationsLoading(false) })
    return () => { live = false }
  }, [id])

  // Resume this session next time the user opens the workspace.
  useEffect(() => { if (id) rememberSession(id) }, [id])
  useEffect(() => { refresh() }, [refresh])

  const _markSaved = useCallback(() => {
    setSaveState('saved')
    if (savedTimer.current) clearTimeout(savedTimer.current)
    savedTimer.current = setTimeout(() => setSaveState('idle'), 2500)
  }, [])

  // Cancel any pending "Saved" timer on unmount.
  useEffect(() => () => { if (savedTimer.current) clearTimeout(savedTimer.current) }, [])

  const send = useCallback(async (text: string) => {
    if (!text.trim() || sending) return
    setSending(true); setError(null); setPendingUser(text); setSaveState('saving')
    try {
      await studioApi.message(id, text)
      await refresh()
      _markSaved()
    } catch (e: any) {
      setError(e?.response?.data?.detail ?? e?.message ?? 'Something went wrong')
      setSaveState('idle')
    } finally {
      setSending(false); setPendingUser(null)
    }
  }, [id, sending, refresh, _markSaved])

  // "New" — start a fresh conversation on the SAME source (clear thread + canvas) without
  // reconnecting. Keeps the URL/session stable (Phase 23 reset).
  const resetWorkspace = useCallback(async () => {
    if (sending) return
    setSaveState('saving')
    try {
      setSession((await studioApi.reset(id)).data.session)
      setError(null)
      _markSaved()
    } catch (e: any) {
      setError(e?.response?.data?.detail ?? 'Could not start a new workspace')
      setSaveState('idle')
    }
  }, [id, sending, _markSaved])

  // A prompt typed on the Data page opens the workspace with ?q=… — send it as the first
  // turn automatically so generation happens here, inside the conversation (Phase 23 s6).
  useEffect(() => {
    if (!session || autoSent.current || sending) return
    if (initialPrompt && session.turns.length === 0) {
      autoSent.current = true
      send(initialPrompt)
    }
  }, [session, initialPrompt, sending, send])

  if (notFound) {
    return (
      <div className="flex-1 grid place-items-center">
        <div className="text-center">
          <p className="text-sm text-foreground">This studio session has expired.</p>
          <Link href="/data" className="text-xs text-primary hover:underline mt-2 inline-block">
            ← Connect a source to start a new one
          </Link>
        </div>
      </div>
    )
  }

  if (!session) {
    return (
      <div className="flex-1 grid place-items-center text-muted-foreground text-sm">
        <span className="inline-flex items-center gap-2"><Sparkles size={15} className="text-primary animate-pulse" /> Opening studio…</span>
      </div>
    )
  }

  const metricCount = session.measures.length + session.ratios.length

  return (
    <div className="flex-1 flex min-h-0">
      {/* left: thread + composer */}
      <div className="w-[400px] shrink-0 border-r border-border flex flex-col min-h-0">
        <header className="flex items-center gap-2.5 px-4 h-14 border-b border-border shrink-0">
          <div className="w-8 h-8 rounded-xl grid place-items-center shrink-0"
               style={{ background: 'hsl(var(--primary))' }}>
            <Sparkles size={15} className="text-white" />
          </div>
          <div className="min-w-0">
            <div className="text-[13.5px] font-semibold text-foreground leading-tight truncate">AI Studio</div>
            <div className="text-[11px] text-muted-foreground flex items-center gap-1 truncate">
              <Database size={10} /> {session.source_name} · {metricCount} metrics
            </div>
          </div>
          <button
            onClick={resetWorkspace}
            disabled={sending || session.turns.length === 0}
            className="ml-auto flex items-center gap-1 text-[11.5px] text-muted-foreground hover:text-foreground transition-colors disabled:opacity-40 disabled:cursor-not-allowed px-2 py-1 rounded-lg hover:bg-muted/30"
            title="Start a new conversation on this source"
          >
            <RotateCcw size={13} /> New
          </button>
          {/* S5: auto-save indicator — appears only during/after mutations */}
          {saveState !== 'idle' && (
            <span className={`flex items-center gap-1 text-[11px] leading-none transition-opacity duration-300 ${
              saveState === 'saving' ? 'text-muted-foreground opacity-80' : 'text-emerald-500'
            }`}>
              {saveState === 'saving'
                ? <><Loader2 size={11} className="animate-spin" />Saving</>
                : <><CheckCircle2 size={11} />Saved</>
              }
            </span>
          )}
          <Link href="/data" className="text-muted-foreground/60 hover:text-foreground transition-colors" title="Connect a different source">
            <Plug size={15} />
          </Link>
        </header>

        <StudioThread turns={session.turns} sending={sending} pendingUser={pendingUser} />
        <StudioComposer session={session} sending={sending} onSend={send} error={error}
                        recommendations={recommendations} />
      </div>

      {/* right: live canvas */}
      <StudioCanvas session={session} onSwitch={send}
                    recommendations={recommendations} recommendationsLoading={recommendationsLoading} />
    </div>
  )
}
