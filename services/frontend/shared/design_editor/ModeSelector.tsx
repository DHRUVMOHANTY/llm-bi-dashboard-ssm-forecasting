'use client'

// ── Design Editor · Mode selector ─────────────────────────────────────────────────
//
// A vertical list of communication registers (style / visual modes). Each mode is a
// cognition-safe bundle of token overrides — selecting one re-derives the whole surface
// through the existing pipeline. Includes an "Auto" row to clear back to the generated default.

import { Check } from 'lucide-react'

import { EDIT_ACCENT, EDIT_BORDER_ACTIVE } from './editorTokens'

export interface ModeOption {
  id: string
  label: string
  description?: string
}

interface ModeSelectorProps {
  options: ModeOption[]
  /** null = auto (use the generated/cognition default) */
  current: string | null
  onSelect: (id: string | null) => void
  autoLabel?: string
  autoHint?: string
}

export function ModeSelector({ options, current, onSelect, autoLabel = 'Auto', autoHint = 'follow cognition' }: ModeSelectorProps) {
  const rows: { id: string | null; label: string; description?: string }[] = [
    { id: null, label: autoLabel, description: autoHint },
    ...options,
  ]
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      {rows.map((r) => {
        const active = (r.id ?? null) === (current ?? null)
        return (
          <button
            key={r.id ?? '__auto'}
            onClick={() => onSelect(r.id)}
            style={{
              display: 'flex', alignItems: 'center', gap: 10, textAlign: 'left', cursor: 'pointer',
              padding: '9px 11px', borderRadius: 10, width: '100%',
              border: active ? EDIT_BORDER_ACTIVE : '1px solid #24272f',
              background: active ? 'rgba(139,92,246,0.12)' : '#16181e',
              transition: 'border-color 0.15s, background 0.15s',
            }}
          >
            <div style={{ width: 16, height: 16, borderRadius: '50%', flexShrink: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', border: active ? 'none' : '1px solid #3a3d46', background: active ? EDIT_ACCENT : 'transparent' }}>
              {active && <Check size={11} color="#fff" />}
            </div>
            <div style={{ minWidth: 0 }}>
              <div style={{ fontSize: 12.5, fontWeight: 600, color: active ? '#e9e2ff' : '#d4d6db' }}>{r.label}</div>
              {r.description && <div style={{ fontSize: 10.5, color: '#7c828c', marginTop: 1 }}>{r.description}</div>}
            </div>
          </button>
        )
      })}
    </div>
  )
}
