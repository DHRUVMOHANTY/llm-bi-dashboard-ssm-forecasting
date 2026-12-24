'use client'

// ── Dashboard Surface Editor · Widget inspector ───────────────────────────────────
//
// Canva/Gamma-style side inspector for the selected widget: edit title, swap chart type
// (data-compatible), remove. Every change is an override; the runtime re-derives.

import { Trash2, X, RotateCcw } from 'lucide-react'
import type { WidgetSchema } from '@/shared/schema_types/dashboard'
import { useDashboardEditor } from './dashboardEditorStore'
import { EDIT_ACCENT_SOFT, EDIT_ACCENT_BG, EDIT_BORDER_ACTIVE } from '@/shared/design_editor/editorTokens'

const fieldStyle: React.CSSProperties = {
  width: '100%', background: '#14161c', border: '1px solid #2a2d36', borderRadius: 8,
  padding: '7px 9px', color: '#e8eaed', fontSize: 12.5, outline: 'none', fontFamily: 'Inter, system-ui, sans-serif',
}

function chartOptions(w: any): string[] {
  const d = w.computedData
  if (d?.items?.length && !d?.series?.length) return ['donut', 'pie', 'treemap', 'funnel']
  return ['line', 'bar', 'area', 'stacked_bar']
}

export function WidgetInspector({ dashId, widget, onClose }: { dashId: string; widget: WidgetSchema; onClose: () => void }) {
  const { patch, removeWidget, resetWidget, select } = useDashboardEditor()
  const hasWidgetEdits = useDashboardEditor((s) => s.hasWidgetEdits)
  const w = widget as any
  const id = widget.id
  const edited = hasWidgetEdits(dashId, id)

  return (
    <div
      style={{
        position: 'fixed', top: 64, right: 14, bottom: 14, zIndex: 50, width: 280,
        display: 'flex', flexDirection: 'column',
        background: 'rgba(13,15,20,0.97)', backdropFilter: 'blur(8px)',
        border: '1px solid #262932', borderRadius: 14, boxShadow: '0 20px 50px rgba(0,0,0,0.55)',
        fontFamily: 'Inter, system-ui, sans-serif',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '12px 14px', borderBottom: '1px solid #23262e' }}>
        <span style={{ fontSize: 10, fontWeight: 700, color: EDIT_ACCENT_SOFT, textTransform: 'uppercase', letterSpacing: '0.1em', background: EDIT_ACCENT_BG, padding: '3px 8px', borderRadius: 6 }}>{widget.type} widget</span>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          {edited && (
            <button onClick={() => resetWidget(dashId, id)} title="Revert this widget to generated"
              style={{ display: 'flex', alignItems: 'center', gap: 4, background: 'none', border: 'none', color: '#9aa0aa', cursor: 'pointer', fontSize: 11 }}>
              <RotateCcw size={12} /> Reset
            </button>
          )}
          <button onClick={onClose} style={{ background: 'none', border: 'none', color: '#9aa0aa', cursor: 'pointer' }}><X size={15} /></button>
        </div>
      </div>

      <div style={{ flex: 1, overflowY: 'auto', padding: 14, display: 'flex', flexDirection: 'column', gap: 16 }}>
        <label style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          <span style={{ fontSize: 10.5, color: '#7c828c' }}>Title</span>
          <input value={w.title ?? ''} onChange={(e) => patch(dashId, id, { fields: { title: e.target.value } })} style={fieldStyle} />
        </label>

        {widget.type === 'chart' && (
          <div>
            <div style={{ fontSize: 10.5, color: '#7c828c', marginBottom: 6 }}>Chart type</div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
              {chartOptions(w).map((c) => {
                const active = w.chartType === c
                return (
                  <button key={c} onClick={() => patch(dashId, id, { chartType: c as any })}
                    style={{ padding: '6px 10px', borderRadius: 8, fontSize: 11.5, cursor: 'pointer',
                      border: active ? EDIT_BORDER_ACTIVE : '1px solid #2a2d36',
                      background: active ? 'rgba(139,92,246,0.16)' : '#14161c', color: active ? '#c9bdf5' : '#aeb2ba' }}>
                    {c.replace('_', ' ')}
                  </button>
                )
              })}
            </div>
          </div>
        )}

        <button
          onClick={() => { removeWidget(dashId, id); select(null) }}
          style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6, padding: '9px 0', borderRadius: 9, cursor: 'pointer', border: '1px solid #5a2b2b', background: 'rgba(239,68,68,0.08)', color: '#f3a3a3', fontSize: 12.5, marginTop: 'auto' }}
        >
          <Trash2 size={13} /> Remove widget
        </button>
      </div>
    </div>
  )
}
