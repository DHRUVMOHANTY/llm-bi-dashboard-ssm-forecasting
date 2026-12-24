'use client'

// ── Design Editor · Theme picker ──────────────────────────────────────────────────
//
// A theme is a communication identity, not a color preset. Each option previews its
// own gradient + accent so the choice reads visually. Generic over dashboard and
// presentation theme sets.

import { Check } from 'lucide-react'

export interface ThemeSwatch {
  id: string
  label: string
  description?: string
  bg: string
  accent: string
  fg: string
  isDark: boolean
}

interface ThemePickerProps {
  themes: ThemeSwatch[]
  current: string
  onSelect: (id: string) => void
}

export function ThemePicker({ themes, current, onSelect }: ThemePickerProps) {
  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
      {themes.map((t) => {
        const active = t.id === current
        return (
          <button
            key={t.id}
            onClick={() => onSelect(t.id)}
            title={t.description}
            style={{
              position: 'relative', textAlign: 'left', cursor: 'pointer',
              borderRadius: 12, overflow: 'hidden', padding: 0,
              border: active ? `1.5px solid ${t.accent}` : '1px solid #2a2d36',
              background: '#16181e',
              boxShadow: active ? `0 0 0 3px ${t.accent}22` : 'none',
              transition: 'border-color 0.15s, box-shadow 0.15s',
            }}
          >
            {/* Preview swatch */}
            <div
              style={{
                height: 54, position: 'relative',
                background: `radial-gradient(circle at 80% 30%, ${t.accent}, transparent 60%), ${t.bg}`,
              }}
            >
              {/* mini "type + accent" mock */}
              <div style={{ position: 'absolute', left: 10, bottom: 9, display: 'flex', flexDirection: 'column', gap: 4 }}>
                <div style={{ width: 46, height: 5, borderRadius: 3, background: t.fg, opacity: 0.85 }} />
                <div style={{ width: 28, height: 5, borderRadius: 3, background: t.accent }} />
              </div>
              {active && (
                <div style={{ position: 'absolute', top: 7, right: 7, width: 18, height: 18, borderRadius: '50%', background: t.accent, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                  <Check size={11} color={t.isDark ? '#0a0a0a' : '#fff'} />
                </div>
              )}
            </div>
            {/* Label */}
            <div style={{ padding: '8px 10px 10px' }}>
              <div style={{ fontSize: 12, fontWeight: 600, color: '#e8eaed' }}>{t.label}</div>
              {t.description && (
                <div style={{ fontSize: 10, color: '#7c828c', marginTop: 2, lineHeight: 1.35, overflow: 'hidden', textOverflow: 'ellipsis', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical' }}>
                  {t.description}
                </div>
              )}
            </div>
          </button>
        )
      })}
    </div>
  )
}
