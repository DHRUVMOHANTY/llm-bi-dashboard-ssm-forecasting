'use client'

// ── Aurora primitives (showcase build) ───────────────────────────────────────────
// Register-aware building blocks for Design Language V5. Light-ink (app) and
// dark-cinematic (stage) share one spec; only the ramp swaps. Pure presentation —
// no data, no backend, no global-token changes.

import React from 'react'
import { ramp, FONT, DATA, RADIUS, type Register } from './tokens'

// ── B1 · Figure — the atomic number (the executive-credibility keystone) ──────────
type FigureKind = 'currency' | 'percent' | 'count' | 'plain'

function splitFigure(
  value: number,
  kind: FigureKind,
  compact: boolean,
  precision?: number,
): { pre?: string; num: string; suf?: string } {
  const sign = value < 0 ? '-' : ''
  const abs = Math.abs(value)
  if (compact && abs >= 1000) {
    const tiers: [number, string][] = [[1e9, 'B'], [1e6, 'M'], [1e3, 'K']]
    for (const [base, suf] of tiers) {
      if (abs >= base) {
        const n = abs / base
        const num = n >= 100 ? n.toFixed(0) : n.toFixed(1)
        return { pre: kind === 'currency' ? '$' : undefined, num: `${sign}${num}`, suf }
      }
    }
  }
  const p = precision ?? (kind === 'percent' ? 1 : kind === 'currency' ? 0 : 0)
  const num = abs.toLocaleString('en-US', { minimumFractionDigits: p, maximumFractionDigits: p })
  return {
    pre: kind === 'currency' ? '$' : undefined,
    num: `${sign}${num}`,
    suf: kind === 'percent' ? '%' : undefined,
  }
}

export function Figure({
  value, kind = 'plain', compact = false, precision, size = 18, color, register = 'app',
}: {
  value: number; kind?: FigureKind; compact?: boolean; precision?: number
  size?: number; color?: string; register?: Register
}) {
  const r = ramp(register)
  const { pre, num, suf } = splitFigure(value, kind, compact, precision)
  const unit = { fontSize: '0.62em', color: r.ink500, fontWeight: 500, letterSpacing: 0 }
  return (
    <span style={{
      fontFamily: FONT.num, fontVariantNumeric: 'tabular-nums', fontFeatureSettings: '"tnum" 1',
      color: color ?? r.ink900, fontSize: size, fontWeight: 600, letterSpacing: '-0.01em',
      whiteSpace: 'nowrap', lineHeight: 1,
    }}>
      {pre && <span style={unit}>{pre}</span>}
      {num}
      {suf && <span style={{ ...unit, marginLeft: 1 }}>{suf}</span>}
    </span>
  )
}

// ── B2 · Delta — arrow + shape + color (never color-only) ─────────────────────────
export function Delta({ value, register = 'app' }: { value: number; register?: Register }) {
  const r = ramp(register)
  const neutral = value === 0
  const up = value > 0
  const color = neutral ? r.ink500 : up ? DATA.positive : DATA.negative
  return (
    <span style={{
      display: 'inline-flex', alignItems: 'center', gap: 3,
      fontFamily: FONT.num, fontVariantNumeric: 'tabular-nums',
      fontSize: 12, fontWeight: 600, color,
      background: `${color}14`, padding: '2px 7px', borderRadius: RADIUS.tag,
    }}>
      <span style={{ fontSize: 10, lineHeight: 1 }}>{neutral ? '—' : up ? '▲' : '▼'}</span>
      {value > 0 ? '+' : ''}{value.toFixed(1)}%
    </span>
  )
}

// ── B3 · Tag — monochrome by default; tone only when it means state ───────────────
type Tone = 'neutral' | 'positive' | 'negative' | 'caution' | 'accent'
export function Tag({ children, tone = 'neutral', register = 'app' }: {
  children: React.ReactNode; tone?: Tone; register?: Register
}) {
  const r = ramp(register)
  const map: Record<Tone, { fg: string; bg: string }> = {
    neutral: { fg: r.ink500, bg: register === 'stage' ? 'rgba(255,255,255,0.06)' : 'rgba(11,18,32,0.05)' },
    positive: { fg: DATA.positive, bg: `${DATA.positive}14` },
    negative: { fg: DATA.negative, bg: `${DATA.negative}14` },
    caution: { fg: DATA.caution, bg: `${DATA.caution}14` },
    accent: { fg: r.accent, bg: r.accentSoft },
  }
  const c = map[tone]
  return (
    <span style={{
      display: 'inline-flex', alignItems: 'center', gap: 5,
      fontFamily: FONT.ui, fontSize: 11, fontWeight: 600,
      color: c.fg, background: c.bg, padding: '2px 8px', borderRadius: RADIUS.tag,
    }}>
      {tone !== 'neutral' && (
        <span style={{ width: 5, height: 5, borderRadius: 999, background: c.fg }} />
      )}
      {children}
    </span>
  )
}

// ── A2 · Button — solid accent primary, NEVER a gradient ──────────────────────────
type BtnKind = 'primary' | 'secondary' | 'ghost' | 'destructive'
export function Button({ children, kind = 'primary', register = 'app', icon }: {
  children: React.ReactNode; kind?: BtnKind; register?: Register; icon?: React.ReactNode
}) {
  const r = ramp(register)
  const base: React.CSSProperties = {
    display: 'inline-flex', alignItems: 'center', gap: 7,
    fontFamily: FONT.ui, fontSize: 13, fontWeight: 600,
    height: 36, padding: '0 14px', borderRadius: RADIUS.control,
    border: '1px solid transparent', cursor: 'pointer', whiteSpace: 'nowrap',
  }
  const styles: Record<BtnKind, React.CSSProperties> = {
    primary: { ...base, background: r.accent, color: '#fff' },
    secondary: { ...base, background: r.surface, color: r.ink700, borderColor: r.hairline },
    ghost: { ...base, background: 'transparent', color: r.ink500 },
    destructive: { ...base, background: DATA.negative, color: '#fff' },
  }
  return <button style={styles[kind]}>{icon}{children}</button>
}

// ── B4 · KPI / Stat block — one lead, the rest support (the reading hierarchy) ─────
export function Kpi({
  label, value, kind = 'plain', compact, delta, spark, variant = 'support', register = 'app',
}: {
  label: string; value: number; kind?: FigureKind; compact?: boolean
  delta?: number; spark?: number[]; variant?: 'lead' | 'support'; register?: Register
}) {
  const r = ramp(register)
  const lead = variant === 'lead'
  return (
    <div style={{
      display: 'flex', flexDirection: 'column', justifyContent: lead ? 'space-between' : 'center',
      gap: lead ? 10 : 6, height: '100%',
      border: `1px solid ${r.hairline}`, background: r.surface,
      borderRadius: RADIUS.card, padding: lead ? '18px 20px' : '14px 16px',
    }}>
      <div>
        <div style={{ fontFamily: FONT.ui, fontSize: lead ? 12 : 11, fontWeight: 600, color: r.ink500, letterSpacing: '-0.005em' }}>
          {label}
        </div>
        <div style={{ display: 'flex', alignItems: 'flex-end', gap: 10, marginTop: lead ? 8 : 5, flexWrap: 'wrap' }}>
          <Figure value={value} kind={kind} compact={compact} size={lead ? 44 : 26} register={register} />
          {delta !== undefined && <span style={{ marginBottom: lead ? 6 : 2 }}><Delta value={delta} register={register} /></span>}
        </div>
      </div>
      {lead && spark && <Sparkline values={spark} register={register} />}
    </div>
  )
}

export function Sparkline({ values, register = 'app' }: { values: number[]; register?: Register }) {
  const r = ramp(register)
  const min = Math.min(...values), max = Math.max(...values), range = max - min || 1
  const W = 100, H = 26
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * W},${H - ((v - min) / range) * (H - 4) + 2}`).join(' ')
  return (
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" style={{ width: '100%', height: 26, display: 'block', opacity: 0.85 }}>
      <polyline points={pts} fill="none" stroke={r.accent} strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}
