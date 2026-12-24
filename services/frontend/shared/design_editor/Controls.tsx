'use client'

import { EDIT_ACCENT } from './editorTokens'

// ── Design Editor · Primitive controls ────────────────────────────────────────────
//
// Bounded, cognition-safe inputs for the design panel — a slider (clamped range) and a
// toggle. They never expose freeform values; every knob has hard min/max so an edit
// can't push the surface outside executive-grade bounds.

export function Slider({
  label, value, min, max, step = 0.05, onChange, format,
}: {
  label: string
  value: number
  min: number
  max: number
  step?: number
  onChange: (v: number) => void
  format?: (v: number) => string
}) {
  return (
    <div style={{ marginBottom: 4 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: 6 }}>
        <span style={{ fontSize: 12, color: '#c8ccd4' }}>{label}</span>
        <span style={{ fontSize: 11, color: '#8b919b', fontFamily: 'ui-monospace, monospace' }}>
          {format ? format(value) : value.toFixed(2)}
        </span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        style={{ width: '100%', accentColor: EDIT_ACCENT, cursor: 'pointer', height: 4 }}
      />
    </div>
  )
}

export function Toggle({
  label, description, checked, onChange,
}: {
  label: string
  description?: string
  checked: boolean
  onChange: (b: boolean) => void
}) {
  return (
    <button
      onClick={() => onChange(!checked)}
      style={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12,
        width: '100%', padding: '9px 11px', borderRadius: 10, cursor: 'pointer', textAlign: 'left',
        border: '1px solid #24272f', background: '#16181e',
      }}
    >
      <span style={{ minWidth: 0 }}>
        <span style={{ fontSize: 12.5, fontWeight: 600, color: '#d4d6db', display: 'block' }}>{label}</span>
        {description && <span style={{ fontSize: 10.5, color: '#7c828c' }}>{description}</span>}
      </span>
      <span
        style={{
          flexShrink: 0, width: 36, height: 20, borderRadius: 999, position: 'relative',
          background: checked ? EDIT_ACCENT : '#3a3d46', transition: 'background 0.18s',
        }}
      >
        <span
          style={{
            position: 'absolute', top: 2, left: checked ? 18 : 2, width: 16, height: 16, borderRadius: '50%',
            background: '#fff', transition: 'left 0.18s',
          }}
        />
      </span>
    </button>
  )
}
