'use client'

// ── Communication Studio · generation overlay (dark) ──────────────────────────────
import { useEffect, useState } from 'react'
import { Check, Loader2, Sparkles } from 'lucide-react'
import type { CommunicationPlan } from '@/shared/utilities/api'
import { PIPELINE_STAGES } from './constants'

export function GeneratingOverlay({ plan }: { plan: CommunicationPlan | null }) {
  const [stage, setStage] = useState(0)
  const surface = plan?.surface ?? 'presentation'
  useEffect(() => {
    const id = setInterval(() => setStage((s) => Math.min(s + 1, PIPELINE_STAGES.length - 1)), 1100)
    return () => clearInterval(id)
  }, [])
  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center" style={{ background: 'rgba(8,11,20,0.78)', backdropFilter: 'blur(8px)' }}>
      <div className="absolute inset-0 pointer-events-none" style={{ background: 'radial-gradient(60% 50% at 50% 38%, rgba(99,102,241,0.2), transparent 70%)' }} />
      <div className="relative w-[440px] max-w-[90vw] rounded-2xl border border-primary/20 bg-card/90 p-6" style={{ boxShadow: '0 30px 80px rgba(0,0,0,0.55)' }}>
        <div className="flex items-center gap-2.5 mb-5">
          <div className="w-8 h-8 rounded-xl flex items-center justify-center text-white" style={{ background: 'hsl(var(--primary))' }}><Sparkles size={15} /></div>
          <div>
            <div className="text-[13px] font-semibold text-foreground">Composing your {surface}</div>
            <div className="text-[11px] text-muted-foreground">{plan ? `${plan.audience} · ${(plan.archetype_override ?? 'auto').replace('_', ' ')} · ${plan.verbosity}` : 'planning…'}</div>
          </div>
        </div>
        <div className="space-y-2.5">
          {PIPELINE_STAGES.map((label, i) => {
            const done = i < stage, active = i === stage
            return (
              <div key={label} className="flex items-center gap-2.5">
                <span className="w-5 h-5 rounded-full flex items-center justify-center shrink-0" style={{
                  background: done ? 'rgba(16,185,129,0.16)' : active ? 'rgba(99,102,241,0.18)' : 'hsl(var(--muted)/0.4)',
                  border: `1px solid ${done ? 'rgba(16,185,129,0.5)' : active ? 'rgba(99,102,241,0.5)' : 'hsl(var(--border))'}`,
                }}>
                  {done ? <Check size={11} className="text-emerald-400" /> : active ? <Loader2 size={11} className="animate-spin text-primary" /> : <span className="w-1 h-1 rounded-full bg-muted-foreground/40" />}
                </span>
                <span className="text-[12.5px]" style={{ color: done ? 'hsl(var(--muted-foreground))' : active ? 'hsl(var(--foreground))' : 'hsl(var(--muted-foreground)/0.55)' }}>{label}</span>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
