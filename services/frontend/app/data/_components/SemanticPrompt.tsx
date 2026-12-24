'use client'

import { useState, useRef, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import {
  Sparkles, Loader2, ArrowRight, Wand2, LayoutDashboard, MonitorPlay,
  TrendingUp, Users, Globe, Package, LineChart, ShieldAlert, Target,
} from 'lucide-react'
import {
  connectorsApi, studioApi, type ConnectionConfig, type SemanticEntities, type SemanticPlan,
} from '@/shared/utilities/connectors'
import { rememberSession } from '@/shared/utilities/workspace'
import { BUSINESS_QUESTIONS, type BQIcon } from '@/communication_studio/constants'

const GRAD = 'hsl(var(--primary))'

const BQ_ICON: Record<BQIcon, React.ElementType> = {
  growth: TrendingUp, customer: Users, regional: Globe,
  product: Package, forecast: LineChart, risk: ShieldAlert, opportunity: Target,
}

export function SemanticPrompt({ config, entities }: { config: ConnectionConfig; entities: SemanticEntities }) {
  const router = useRouter()
  const [prompt, setPrompt] = useState('')
  const [plan, setPlan] = useState<SemanticPlan | null>(null)
  const [generating, setGenerating] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const debounce = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    if (debounce.current) clearTimeout(debounce.current)
    if (!prompt.trim()) { setPlan(null); return }
    debounce.current = setTimeout(async () => {
      try { setPlan((await connectorsApi.plan(config, prompt)).data) } catch { /* ignore */ }
    }, 350)
    return () => { if (debounce.current) clearTimeout(debounce.current) }
  }, [prompt, config])

  const generate = async () => {
    if (!prompt.trim()) return
    setGenerating(true); setError(null)
    try {
      const res = await studioApi.create(config)
      const sid = res.data.session.id
      rememberSession(sid)
      router.push(`/studio/chat/${sid}?q=${encodeURIComponent(prompt)}`)
    } catch (e: any) {
      setGenerating(false)
      setError(e?.response?.data?.detail ?? e?.message ?? 'Could not open the workspace')
    }
  }

  return (
    <div className="rounded-2xl border border-border bg-card/50 p-6">
      <div className="flex items-center gap-2.5 mb-4">
        <div className="w-9 h-9 rounded-xl bg-primary/10 border border-primary/15 flex items-center justify-center text-primary">
          <Sparkles size={17} />
        </div>
        <div>
          <h2 className="text-[15px] font-semibold text-foreground">Ask a business question</h2>
          <p className="text-[12px] text-muted-foreground">Pick a starting point or write your own goal</p>
        </div>
      </div>

      {/* business question chips — replace raw metric names with named business goals */}
      <div className="flex flex-wrap gap-1.5 mb-4">
        {BUSINESS_QUESTIONS.map((bq) => {
          const Icon = BQ_ICON[bq.icon] ?? TrendingUp
          const SurfIcon = bq.surface === 'presentation' ? MonitorPlay : LayoutDashboard
          return (
            <button key={bq.id} onClick={() => setPrompt(bq.prompt)}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border border-primary/20 bg-primary/[0.06] text-[11.5px] text-primary/90 hover:bg-primary/[0.12] hover:border-primary/40 transition-colors">
              <Icon size={11} />
              {bq.label}
              <SurfIcon size={10} className="opacity-50 ml-0.5" />
            </button>
          )
        })}
      </div>

      {/* prompt box */}
      <div className="rounded-xl border border-border bg-background/50 p-3 transition-colors focus-within:border-primary/50">
        <textarea
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="e.g. Executive dashboard on revenue growth and regional performance"
          rows={2}
          className="w-full bg-transparent text-[14px] text-foreground placeholder:text-muted-foreground/40 outline-none resize-none"
        />
      </div>

      {/* plan preview */}
      {plan && (
        <div className="mt-3 rounded-xl border border-primary/15 bg-primary/[0.04] px-3.5 py-3">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold text-primary uppercase tracking-wide mb-2">
            <Wand2 size={12} /> How I read this
          </div>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[12px]">
            <PlanField label="Surface" value={plan.surface} />
            {plan.focus.measures.length > 0 && <PlanField label="Metrics" value={plan.focus.measures.join(', ')} />}
            {plan.focus.dimensions.length > 0 && <PlanField label="By" value={plan.focus.dimensions.join(', ')} />}
            {plan.time_grain && <PlanField label="Grain" value={plan.time_grain} />}
            <PlanField label="Style" value={plan.verbosity} />
          </div>
        </div>
      )}

      {error && <div className="mt-3 text-[12px] text-destructive">{error}</div>}

      <button
        onClick={generate}
        disabled={!prompt.trim() || generating}
        className="mt-4 w-full flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-[13px] font-medium text-white transition-opacity disabled:opacity-50"
        style={{ background: GRAD }}
      >
        {generating
          ? <><Loader2 size={15} className="animate-spin" /> Opening your workspace&hellip;</>
          : <>Generate <ArrowRight size={15} /></>}
      </button>
    </div>
  )
}

function PlanField({ label, value }: { label: string; value: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className="text-[10px] uppercase tracking-wide text-muted-foreground/60">{label}</span>
      <span className="text-foreground font-medium capitalize">{value}</span>
    </span>
  )
}
