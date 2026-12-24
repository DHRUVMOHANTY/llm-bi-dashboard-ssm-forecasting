'use client'

// ── Communication Studio · design language card (dark) ────────────────────────────
import { Palette, Compass, Type, Film, Stars } from 'lucide-react'
import type { SurfaceDesign } from '@/shared/utilities/api'

export function DesignPreview({ design }: { design: SurfaceDesign | null }) {
  if (!design) {
    return (
      <div className="p-4 rounded-2xl border border-border bg-card/40 text-[12px] text-muted-foreground/70">
        Describe a communication and the studio chooses a design language here.
      </div>
    )
  }
  const accent = design.accent_hex || '#6366f1'
  const mode = design.surface === 'dashboard' ? design.visual_mode : design.surface === 'memo' ? 'document' : design.style_mode
  const cine = Math.round(Math.max(0, Math.min(1, 0.5 + design.cinematic_boost)) * 100)

  return (
    <div className="rounded-2xl border bg-card/50 overflow-hidden" style={{ borderColor: `${accent}40` }}>
      <div className="relative p-4 pb-3" style={{ background: `linear-gradient(135deg, ${accent}26, transparent 65%)` }}>
        <Stars size={18} className="absolute top-3 right-3" style={{ color: `${accent}66` }} />
        <div className="flex items-center gap-3">
          <div className="w-11 h-11 rounded-xl text-white flex items-center justify-center shrink-0" style={{ background: accent }}>
            <Palette size={20} />
          </div>
          <div className="min-w-0">
            <h3 className="text-[14px] font-bold text-foreground leading-tight truncate">{design.design_name}</h3>
            <p className="text-[11px] text-muted-foreground">{design.layout_label}</p>
          </div>
        </div>
      </div>
      <div className="px-4 pb-4 pt-1 flex flex-wrap gap-1.5">
        <Chip icon={Compass} label={String(mode ?? '—')} />
        {design.font_preset && <Chip icon={Type} label={design.font_preset} />}
        {design.surface === 'presentation' && <Chip icon={Film} label={`Cinematic ${cine}%`} />}
      </div>
    </div>
  )
}

function Chip({ icon: Icon, label }: { icon: React.ElementType; label: string }) {
  return (
    <span className="px-2 py-1 rounded-lg text-[11px] flex items-center gap-1.5 capitalize border border-border bg-background/40 text-muted-foreground">
      <Icon size={12} /> {label.replace('_', ' ')}
    </span>
  )
}
