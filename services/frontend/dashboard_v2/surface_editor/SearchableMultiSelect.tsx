'use client'

// ── Smart KPI & Chart Picker · generic searchable multi-select combobox ───────────────
//
// Reusable for both the KPI dropdown and the Chart-type dropdown (mission Steps 1-10):
// instant filtering (name + alias + sublabel), semantic/icon badges, an optional advisory
// "Suggested" group, multi-select with per-item + "clear all" removal, empty states, and
// full keyboard support (arrows / enter / esc / tab / type-to-search).

import { useEffect, useMemo, useRef, useState } from 'react'
import { Check, ChevronDown, X } from 'lucide-react'
import { EDIT_ACCENT, EDIT_ACCENT_BG, EDIT_ACCENT_BG_STRONG, EDIT_BORDER_ACTIVE } from '@/shared/design_editor/editorTokens'

export interface MultiSelectItem {
  key: string
  label: string
  badge?: string
  sublabel?: string
  /** Extra text (e.g. joined aliases) matched by search but never shown. */
  searchText?: string
}

interface Props {
  items: MultiSelectItem[]
  selected: string[]
  onChange: (keys: string[]) => void
  suggestedKeys?: string[]
  placeholder: string
  emptyText: string      // shown when `items` is empty (nothing discoverable at all)
  helperText: string     // shown under the control when nothing is selected yet
  disabled?: boolean
}

function norm(s: string): string {
  return s.toLowerCase().trim()
}

export function SearchableMultiSelect({
  items, selected, onChange, suggestedKeys, placeholder, emptyText, helperText, disabled,
}: Props) {
  const [open, setOpen] = useState(false)
  const [q, setQ] = useState('')
  const [activeIdx, setActiveIdx] = useState(0)
  const rootRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const byKey = useMemo(() => new Map(items.map((i) => [i.key, i])), [items])

  const filtered = useMemo(() => {
    const query = norm(q)
    if (!query) return items
    return items.filter((i) => {
      const hay = `${norm(i.label)} ${norm(i.sublabel ?? '')} ${norm(i.searchText ?? '')}`
      return hay.includes(query)
    })
  }, [items, q])

  // Suggested-first ordering only applies while the search box is empty.
  const ordered = useMemo(() => {
    if (q.trim() || !suggestedKeys?.length) return filtered
    const sugSet = new Set(suggestedKeys)
    const sug = filtered.filter((i) => sugSet.has(i.key))
    const rest = filtered.filter((i) => !sugSet.has(i.key))
    return [...sug, ...rest]
  }, [filtered, q, suggestedKeys])

  const showSuggestedDivider = !q.trim() && !!suggestedKeys?.length
    && ordered.some((i) => suggestedKeys!.includes(i.key)) && ordered.some((i) => !suggestedKeys!.includes(i.key))

  useEffect(() => { setActiveIdx(0) }, [q, open])

  useEffect(() => {
    if (!open) return
    const onDocClick = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', onDocClick)
    return () => document.removeEventListener('mousedown', onDocClick)
  }, [open])

  const toggle = (key: string) => {
    onChange(selected.includes(key) ? selected.filter((k) => k !== key) : [...selected, key])
  }
  const clearAll = () => onChange([])
  const remove = (key: string) => onChange(selected.filter((k) => k !== key))

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setOpen(true)
      setActiveIdx((i) => Math.min(i + 1, ordered.length - 1))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setActiveIdx((i) => Math.max(i - 1, 0))
    } else if (e.key === 'Enter') {
      e.preventDefault()
      const item = ordered[activeIdx]
      if (item) toggle(item.key)
    } else if (e.key === 'Escape') {
      setOpen(false)
      inputRef.current?.blur()
    } else if (e.key === 'Tab') {
      setOpen(false)
    }
  }

  if (!items.length) {
    return <div style={{ fontSize: 11, color: '#6b7280', padding: '4px 0' }}>{emptyText}</div>
  }

  return (
    <div ref={rootRef} style={{ position: 'relative', display: 'flex', flexDirection: 'column', gap: 4 }}>
      {selected.length > 0 && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4, alignItems: 'center' }}>
          {selected.map((k) => {
            const item = byKey.get(k)
            if (!item) return null
            return (
              <span
                key={k}
                style={{
                  display: 'flex', alignItems: 'center', gap: 3, height: 20, padding: '0 6px 0 8px',
                  borderRadius: 10, fontSize: 10.5, fontWeight: 600, color: '#c9bdf5',
                  background: EDIT_ACCENT_BG_STRONG, border: `1px solid ${EDIT_ACCENT}`,
                }}
              >
                {item.badge && <span aria-hidden>{item.badge}</span>} {item.label}
                <button
                  onClick={() => remove(k)}
                  aria-label={`Remove ${item.label}`}
                  style={{ display: 'flex', border: 'none', background: 'none', color: '#a78bfa', cursor: 'pointer', padding: 0 }}
                >
                  <X size={10} />
                </button>
              </span>
            )
          })}
          <span style={{ fontSize: 10.5, color: '#8b8f99' }}>{selected.length} selected</span>
          <button
            onClick={clearAll}
            style={{ background: 'none', border: 'none', color: '#8b8f99', cursor: 'pointer', fontSize: 10.5, textDecoration: 'underline' }}
          >
            Clear all
          </button>
        </div>
      )}

      <div
        style={{
          display: 'flex', alignItems: 'center', gap: 6, height: 24, padding: '0 8px',
          borderRadius: 7, background: disabled ? '#0e0f13' : '#14161c',
          border: open ? EDIT_BORDER_ACTIVE : '1px solid #2c2f38',
          opacity: disabled ? 0.5 : 1,
        }}
      >
        <input
          ref={inputRef}
          value={q}
          disabled={disabled}
          onChange={(e) => { setQ(e.target.value); setOpen(true) }}
          onFocus={() => setOpen(true)}
          onKeyDown={onKeyDown}
          placeholder={placeholder}
          style={{ flex: 1, background: 'transparent', border: 'none', outline: 'none', color: '#e8eaed', fontSize: 12, width: 220 }}
        />
        <ChevronDown size={12} color="#6b7280" style={{ transform: open ? 'rotate(180deg)' : undefined, transition: 'transform 120ms' }} />
      </div>

      {selected.length === 0 && !open && (
        <span style={{ fontSize: 10.5, color: '#6b7280' }}>{helperText}</span>
      )}

      {open && (
        <div
          role="listbox"
          style={{
            position: 'absolute', top: '100%', left: 0, marginTop: 4, width: 260, maxHeight: 260,
            overflowY: 'auto', background: '#1a1c23', border: '1px solid #2c2f38', borderRadius: 8,
            boxShadow: '0 8px 24px rgba(0,0,0,0.4)', zIndex: 40, padding: 4,
          }}
        >
          {showSuggestedDivider && (
            <div style={{ fontSize: 9.5, letterSpacing: 0.4, textTransform: 'uppercase', color: '#8b8f99', padding: '4px 8px 2px' }}>
              Suggested
            </div>
          )}
          {ordered.length === 0 && (
            <div style={{ fontSize: 11, color: '#6b7280', padding: '8px' }}>No matches for “{q}”.</div>
          )}
          {ordered.map((item, idx) => {
            const isSel = selected.includes(item.key)
            const isActive = idx === activeIdx
            const isFirstNonSuggested = showSuggestedDivider && suggestedKeys?.includes(ordered[idx - 1]?.key ?? '__none__')
              && !suggestedKeys?.includes(item.key)
            return (
              <div key={item.key}>
                {isFirstNonSuggested && (
                  <div style={{ fontSize: 9.5, letterSpacing: 0.4, textTransform: 'uppercase', color: '#8b8f99', padding: '6px 8px 2px' }}>
                    All
                  </div>
                )}
                <div
                  role="option"
                  aria-selected={isSel}
                  onMouseEnter={() => setActiveIdx(idx)}
                  onClick={() => toggle(item.key)}
                  style={{
                    display: 'flex', alignItems: 'center', gap: 7, padding: '6px 8px', borderRadius: 6,
                    cursor: 'pointer', fontSize: 12,
                    background: isActive ? EDIT_ACCENT_BG : 'transparent',
                    color: isSel ? '#c9bdf5' : '#e8eaed',
                  }}
                >
                  <span style={{ width: 14, textAlign: 'center', flexShrink: 0 }} aria-hidden>{item.badge}</span>
                  <span style={{ flex: 1 }}>{item.label}</span>
                  {item.sublabel && <span style={{ fontSize: 10, color: '#6b7280' }}>{item.sublabel}</span>}
                  {isSel && <Check size={12} color={EDIT_ACCENT} />}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
