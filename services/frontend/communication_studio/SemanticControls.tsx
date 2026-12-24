'use client'

// ── Communication Studio · right panel (dark) ─────────────────────────────────────
// Semantic controls the AI pre-fills from the parsed intent. Editing any control sets an
// override that wins over the prompt — the controls stay the source of truth.

import type { CommunicationIntent, CommunicationPlan, StudioControls } from '@/shared/utilities/api'
import { SURFACE_OPTS, ARCHETYPE_OPTS, DENSITY_OPTS, THEME_OPTS, type Opt } from './constants'

type Field = keyof StudioControls

interface Props {
  intent: CommunicationIntent | null
  plan: CommunicationPlan | null
  controls: StudioControls
  onControl: (field: Field, value: string) => void
}

function Label({ children, right }: { children: React.ReactNode; right?: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between mb-2">
      <span className="text-[11px] font-semibold text-muted-foreground/70 tracking-[-0.005em]">{children}</span>
      {right}
    </div>
  )
}

function Segmented({ field, opts, effective, onPick }: {
  field: Field; opts: Opt[]; effective: string; onPick: (field: Field, value: string) => void
}) {
  return (
    <div className="grid gap-1 rounded-xl border border-border p-1 bg-muted/20" style={{ gridTemplateColumns: `repeat(${opts.length},1fr)` }}>
      {opts.map((o) => {
        const on = o.value === effective
        return (
          <button key={o.value} onClick={() => onPick(field, o.value)}
            className={`py-1.5 rounded-lg text-[11.5px] font-medium transition-colors ${on ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:text-foreground'}`}>
            {o.label}
          </button>
        )
      })}
    </div>
  )
}

export function SemanticControls({ intent, plan, controls, onControl }: Props) {
  const eff = {
    surface: controls.surface ?? intent?.surface ?? 'presentation',
    density: controls.density ?? intent?.density ?? 'medium',
    theme: controls.theme ?? plan?.theme ?? 'auto',
  }
  const intensity = plan?.storytelling_intensity ?? 0.6
  const densityLabel = ({ minimal: 'Snapshot', medium: 'Balanced', detailed: 'In-depth' } as Record<string, string>)[eff.density] ?? 'Balanced'

  // The story archetype is DERIVED from the data by the narrative authority — it is never a
  // user choice (forcing "Growth" on a declining business would just be overridden by governance).
  // Surface what was detected, read-only; honest default when nothing has been detected yet.
  const detectedArchetype = (plan as { archetype?: string } | null)?.archetype
    ?? (intent?.archetype && intent.archetype !== 'auto' ? intent.archetype : undefined)
  const detectedLabel = detectedArchetype
    ? (ARCHETYPE_OPTS.find((o) => o.value === detectedArchetype)?.label ?? detectedArchetype.replace(/_/g, ' '))
    : 'Detected from your data'

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-[13px] font-semibold text-foreground">Semantic controls</h3>
        <span className="text-[9.5px] px-1.5 py-0.5 rounded bg-primary/10 text-primary tracking-[-0.005em]">Auto-filled</span>
      </div>

      <div className="space-y-5">
        <div><Label>Surface</Label><Segmented field="surface" opts={SURFACE_OPTS} effective={eff.surface} onPick={onControl} /></div>
        {/* Narrative is DETECTED, not chosen — the data decides the story. Read-only by design. */}
        <div>
          <Label right={<span className="text-[9.5px] px-1.5 py-0.5 rounded bg-muted text-muted-foreground/70 tracking-[-0.005em]">Detected</span>}>Narrative</Label>
          <div className="rounded-lg border border-border bg-muted/20 px-3 py-2">
            <p className="text-[11.5px] font-medium text-foreground/85 capitalize">{detectedLabel}</p>
            <p className="text-[10.5px] text-muted-foreground/60 mt-0.5">
              The story — growth, risk, steady — is detected from your data, not chosen.
            </p>
          </div>
        </div>
        <div>
          <Label right={<span className="text-[11px] font-medium text-primary">{densityLabel}</span>}>Density</Label>
          <Segmented field="density" opts={DENSITY_OPTS} effective={eff.density} onPick={onControl} />
        </div>

        <div>
          <Label>Theme</Label>
          <div className="grid grid-cols-2 gap-1.5">
            {THEME_OPTS.map((o) => {
              const on = o.value === eff.theme
              return (
                <button key={o.value} onClick={() => onControl('theme', o.value)}
                  className={`p-2 rounded-xl text-left transition-colors border ${on ? 'border-primary bg-primary/[0.08]' : 'border-border hover:border-border bg-card/40'}`}>
                  <div className="w-full h-8 rounded-md mb-1.5 flex flex-col gap-1 p-1.5 bg-background/60 border border-border/60">
                    <div className="h-1.5 w-1/2 rounded" style={{ background: on ? 'hsl(var(--primary)/0.5)' : 'hsl(var(--primary)/0.25)' }} />
                    <div className="h-1.5 w-full rounded bg-muted/50" />
                  </div>
                  <p className={`text-[10.5px] font-semibold ${on ? 'text-primary' : 'text-muted-foreground'}`}>{o.label}</p>
                </button>
              )
            })}
          </div>
        </div>

        <div>
          <Label right={<span className="text-[11px] font-medium text-primary">{Math.round(intensity * 100)}%</span>}>Storytelling intensity</Label>
          <div className="h-1.5 rounded-full bg-muted/40 overflow-hidden">
            <div className="h-full rounded-full transition-all" style={{ width: `${intensity * 100}%`, background: 'hsl(var(--primary))' }} />
          </div>
          <p className="text-[10.5px] text-muted-foreground/60 mt-1.5">Higher for investor/board · lower for operational.</p>
        </div>
      </div>
    </div>
  )
}
