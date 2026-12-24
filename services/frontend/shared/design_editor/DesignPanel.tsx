'use client'

// ── Design Editor · Panel shell ───────────────────────────────────────────────────
//
// A slide-in right panel — the constrained "design system" editing surface, shared by
// the dashboard and presentation editors. It hosts cognition-safe controls (theme now;
// visual modes / density next), never raw layout.

import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { X, Sparkles, ShieldCheck } from 'lucide-react'

interface DesignPanelProps {
  open: boolean
  onClose: () => void
  title?: string
  subtitle?: string
  children: React.ReactNode
}

export function DesignPanel({ open, onClose, title = 'Design System', subtitle, children }: DesignPanelProps) {
  // Portal to <body> so the fixed panel escapes any ancestor with backdrop-filter /
  // transform (e.g. the blurred dashboard header), which would otherwise become the
  // containing block for position:fixed and clip the panel.
  const [mounted, setMounted] = useState(false)
  useEffect(() => setMounted(true), [])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    if (open) window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])

  if (!mounted) return null

  return createPortal(
    (
      <>
      {/* Backdrop */}
      <div
        onClick={onClose}
        style={{
          position: 'fixed', inset: 0, zIndex: 60,
          background: 'rgba(0,0,0,0.45)', backdropFilter: 'blur(2px)',
          opacity: open ? 1 : 0, pointerEvents: open ? 'auto' : 'none',
          transition: 'opacity 0.25s ease',
        }}
      />
      {/* Panel */}
      <aside
        style={{
          position: 'fixed', top: 0, right: 0, bottom: 0, zIndex: 61,
          width: 360, maxWidth: '90vw',
          background: 'rgba(12,14,20,0.97)', backdropFilter: 'blur(10px)',
          borderLeft: '1px solid #23262e',
          boxShadow: '-16px 0 48px rgba(0,0,0,0.5)',
          transform: open ? 'translateX(0)' : 'translateX(100%)',
          transition: 'transform 0.28s cubic-bezier(0.22,1,0.36,1)',
          display: 'flex', flexDirection: 'column',
          fontFamily: 'Inter, system-ui, sans-serif',
        }}
      >
        {/* Header */}
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', padding: '18px 20px 14px', borderBottom: '1px solid #23262e' }}>
          <div style={{ display: 'flex', gap: 10 }}>
            <div style={{ width: 30, height: 30, borderRadius: 9, background: '#0C5B52', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
              <Sparkles size={15} color="#fff" />
            </div>
            <div>
              <div style={{ fontSize: 14, fontWeight: 600, color: '#f2f3f5' }}>{title}</div>
              <div style={{ fontSize: 11, color: '#7c828c', marginTop: 1 }}>{subtitle ?? 'Direct the AI design system'}</div>
            </div>
          </div>
          <button
            onClick={onClose}
            style={{ width: 28, height: 28, borderRadius: 7, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#9aa0aa', background: 'transparent', border: 'none', cursor: 'pointer' }}
            aria-label="Close"
          >
            <X size={16} />
          </button>
        </div>

        {/* Body */}
        <div style={{ flex: 1, overflowY: 'auto', padding: '16px 20px 20px' }}>{children}</div>

        {/* Consistency guarantee — every edit is clamped to executive-grade bounds */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '11px 20px', borderTop: '1px solid #23262e', background: 'rgba(16,185,129,0.05)' }}>
          <ShieldCheck size={14} color="#34d399" style={{ flexShrink: 0 }} />
          <span style={{ fontSize: 10.5, color: '#9aa0aa', lineHeight: 1.35 }}>
            Cognition-safe — contrast, readability &amp; hierarchy are auto-protected.
          </span>
        </div>
      </aside>
    </>
    ),
    document.body,
  )
}

// ── Section heading inside the panel ──
export function PanelSection({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <div style={{ marginBottom: 22 }}>
      <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', marginBottom: 10 }}>
        <span style={{ fontSize: 11, fontWeight: 700, letterSpacing: '0.08em', textTransform: 'uppercase', color: '#8b919b' }}>{label}</span>
        {hint && <span style={{ fontSize: 10, color: '#6b7280' }}>{hint}</span>}
      </div>
      {children}
    </div>
  )
}

// ── "Coming next" affordance for sections not yet built (slice 2) ──
export function PanelComingSoon({ items }: { items: string[] }) {
  return (
    <div style={{ borderTop: '1px dashed #2a2d36', paddingTop: 14, marginTop: 4 }}>
      <div style={{ fontSize: 10, color: '#6b7280', marginBottom: 8 }}>NEXT — cognition-safe controls</div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
        {items.map((i) => (
          <span key={i} style={{ fontSize: 10, color: '#7c828c', background: '#16181e', border: '1px solid #2a2d36', borderRadius: 6, padding: '3px 8px' }}>{i}</span>
        ))}
      </div>
    </div>
  )
}
