'use client'

// ── Surface Editor · Slide inspector ──────────────────────────────────────────────
//
// Canva/Gamma-style side inspector for the current slide. Guided + bounded: reorder /
// duplicate / remove, a visible layout toggle, smart (data-compatible) chart types, and
// the full set of editable text fields for that slide type. Every change writes an
// override; rendering re-derives through cognition. No raw geometry, no free layout.

import { useState } from 'react'
import { ArrowLeft, ArrowRight, Copy, Trash2, X, Sparkles, Loader2, RotateCcw } from 'lucide-react'
import type { SlideSchema } from '@/shared/schema_types/presentation'
import { EDIT_ACCENT_SOFT, EDIT_ACCENT_BG, EDIT_BORDER_ACTIVE } from '@/shared/design_editor/editorTokens'
import { presentationsApi } from '@/shared/utilities/api'
import { useEditorStore, type SlideInstance } from './editorStore'

interface Field { key: string; label: string; multiline?: boolean }

// Editable text fields per slide type — "change the whole text", safely.
const FIELDS: Record<string, Field[]> = {
  hero: [{ key: 'title', label: 'Title' }, { key: 'subtitle', label: 'Subtitle' }, { key: 'description', label: 'Description', multiline: true }],
  stat: [{ key: 'title', label: 'Kicker' }, { key: 'label', label: 'Label' }, { key: 'value', label: 'Value (big number)' }, { key: 'unit', label: 'Unit' }, { key: 'context', label: 'Context', multiline: true }],
  kpi: [{ key: 'title', label: 'Title' }, { key: 'subtitle', label: 'Subtitle' }],
  chart: [{ key: 'title', label: 'Title' }, { key: 'subtitle', label: 'Subtitle' }, { key: 'summary', label: 'Analysis', multiline: true }, { key: 'insight', label: 'Key insight', multiline: true }],
  narrative: [{ key: 'title', label: 'Title' }, { key: 'text', label: 'Narrative', multiline: true }, { key: 'quote', label: 'Pull quote', multiline: true }],
  insight: [{ key: 'title', label: 'Title' }, { key: 'subtitle', label: 'Subtitle' }],
  recommendation: [{ key: 'title', label: 'Title' }, { key: 'subtitle', label: 'Subtitle' }],
  summary: [{ key: 'title', label: 'Title' }, { key: 'points', label: 'Points (one per line)', multiline: true }, { key: 'conclusion', label: 'Conclusion', multiline: true }],
  forecast: [{ key: 'title', label: 'Title' }, { key: 'subtitle', label: 'Subtitle' }, { key: 'summary', label: 'Summary', multiline: true }],
}

const LAYOUTS: Record<string, { value: string; label: string }[]> = {
  kpi: [{ value: 'grid', label: 'Grid' }, { value: 'spotlight', label: 'Spotlight' }],
  chart: [{ value: 'split', label: 'Split' }, { value: 'full', label: 'Full bleed' }],
}

const ARRAY_FIELDS = new Set(['points', 'highlights', 'nextSteps'])

function chartTypeOptions(slide: any): string[] {
  const d = slide.computedData
  const hasItems = d?.items?.length
  const hasSeries = d?.series?.length
  if (hasItems && !hasSeries) return ['donut']
  return ['line', 'bar', 'area', 'stacked_bar']
}

interface Props {
  deckId: string
  instances: SlideInstance[]
  slide: SlideSchema
  index: number
  total: number
  onIndexChange: (i: number) => void
  onClose: () => void
}

const fieldStyle: React.CSSProperties = {
  width: '100%', background: '#14161c', border: '1px solid #2a2d36', borderRadius: 8,
  padding: '7px 9px', color: '#e8eaed', fontSize: 12.5, outline: 'none', fontFamily: 'Inter, system-ui, sans-serif',
}

export function SlideInspector({ deckId, instances, slide, index, total, onIndexChange, onClose }: Props) {
  const { move, duplicate, remove, patch, resetSlide } = useEditorStore()
  const s = slide as any
  const id = slide.id
  // Whether THIS slide carries content/layout/chart edits (vs the generated original).
  const hasPatch = useEditorStore((st) => Boolean(st.decks[deckId]?.patches[id]))
  const fields = FIELDS[slide.type] ?? [{ key: 'title', label: 'Title' }]
  const layouts = LAYOUTS[slide.type]

  const valueOf = (key: string) => {
    const v = s[key]
    if (Array.isArray(v)) return v.join('\n')
    return v ?? ''
  }

  return (
    <div
      onMouseDown={(e) => e.stopPropagation()}
      onClick={(e) => e.stopPropagation()}
      style={{
        position: 'absolute', top: 14, right: 14, bottom: 14, zIndex: 40, width: 300,
        display: 'flex', flexDirection: 'column',
        background: 'rgba(13,15,20,0.97)', backdropFilter: 'blur(8px)',
        border: '1px solid #262932', borderRadius: 14, boxShadow: '0 20px 50px rgba(0,0,0,0.55)',
        fontFamily: 'Inter, system-ui, sans-serif',
      }}
    >
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '12px 14px', borderBottom: '1px solid #23262e' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span style={{ fontSize: 10, fontWeight: 700, color: EDIT_ACCENT_SOFT, textTransform: 'uppercase', letterSpacing: '0.1em', background: EDIT_ACCENT_BG, padding: '3px 8px', borderRadius: 6 }}>{slide.type}</span>
          <span style={{ fontSize: 11, color: '#7c828c' }}>slide {index + 1} / {total}</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <button
            onClick={() => resetSlide(deckId, id)}
            disabled={!hasPatch}
            title={hasPatch ? 'Revert this slide to original' : 'No edits on this slide'}
            style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 10.5, padding: '4px 8px', borderRadius: 7, cursor: hasPatch ? 'pointer' : 'default', opacity: hasPatch ? 1 : 0.4, border: '1px solid #2c2f38', background: '#191b22', color: '#aeb2ba' }}
          >
            <RotateCcw size={11} /> Reset slide
          </button>
          <button onClick={onClose} style={{ background: 'none', border: 'none', color: '#9aa0aa', cursor: 'pointer' }}><X size={15} /></button>
        </div>
      </div>

      <div style={{ flex: 1, overflowY: 'auto', padding: '14px', display: 'flex', flexDirection: 'column', gap: 16 }}>
        {/* Structure */}
        <Section label="Position">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
            <Btn disabled={index === 0} onClick={() => { move(deckId, instances, id, -1); onIndexChange(Math.max(0, index - 1)) }}><ArrowLeft size={13} /> Back</Btn>
            <Btn disabled={index >= total - 1} onClick={() => { move(deckId, instances, id, 1); onIndexChange(Math.min(total - 1, index + 1)) }}><ArrowRight size={13} /> Forward</Btn>
            <Btn onClick={() => duplicate(deckId, instances, id)}><Copy size={12} /> Duplicate</Btn>
            <Btn danger disabled={total <= 1} onClick={() => { remove(deckId, instances, id); onIndexChange(Math.max(0, Math.min(index, total - 2))) }}><Trash2 size={12} /> Remove</Btn>
          </div>
        </Section>

        {/* Layout */}
        {layouts && (
          <Section label="Layout">
            <div style={{ display: 'flex', gap: 6 }}>
              {layouts.map((l) => {
                const active = (s.layout ?? layouts[0].value) === l.value
                return (
                  <button key={l.value} onClick={() => patch(deckId, id, { layout: l.value })}
                    style={{ flex: 1, padding: '8px 0', borderRadius: 8, fontSize: 12, cursor: 'pointer',
                      border: active ? EDIT_BORDER_ACTIVE : '1px solid #2a2d36',
                      background: active ? 'rgba(139,92,246,0.16)' : '#14161c', color: active ? '#c9bdf5' : '#aeb2ba' }}>
                    {l.label}
                  </button>
                )
              })}
            </div>
          </Section>
        )}

        {/* Chart type */}
        {slide.type === 'chart' && (
          <Section label="Chart type">
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
              {chartTypeOptions(s).map((c) => {
                const active = s.chartType === c
                return (
                  <button key={c} onClick={() => patch(deckId, id, { chartType: c as any })}
                    style={{ padding: '6px 10px', borderRadius: 8, fontSize: 11.5, cursor: 'pointer',
                      border: active ? EDIT_BORDER_ACTIVE : '1px solid #2a2d36',
                      background: active ? 'rgba(139,92,246,0.16)' : '#14161c', color: active ? '#c9bdf5' : '#aeb2ba' }}>
                    {c.replace('_', ' ')}
                  </button>
                )
              })}
            </div>
          </Section>
        )}

        {/* Content */}
        <Section label="Content">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {fields.map((f) => (
              <label key={f.key} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                <span style={{ fontSize: 10.5, color: '#7c828c' }}>{f.label}</span>
                {f.multiline ? (
                  <>
                    <textarea
                      value={valueOf(f.key)}
                      rows={f.key === 'points' ? 5 : 3}
                      onChange={(e) => patch(deckId, id, { fields: { [f.key]: e.target.value } })}
                      style={{ ...fieldStyle, resize: 'vertical', lineHeight: 1.5 }}
                    />
                    {f.key !== 'points' && (
                      <AiRefineRow text={valueOf(f.key)} slideType={slide.type} onResult={(t) => patch(deckId, id, { fields: { [f.key]: t } })} />
                    )}
                  </>
                ) : (
                  <input
                    value={valueOf(f.key)}
                    onChange={(e) => patch(deckId, id, { fields: { [f.key]: e.target.value } })}
                    style={fieldStyle}
                  />
                )}
              </label>
            ))}
          </div>
        </Section>

        {/* Insight cards — edit each box's text */}
        {slide.type === 'insight' && Array.isArray(s.insights) && (
          <Section label="Insight cards">
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {s.insights.map((it: any, i: number) => (
                <label key={i} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                  <span style={{ fontSize: 10.5, color: '#7c828c' }}>Card {i + 1}{it.severity ? ` · ${it.severity}` : ''}</span>
                  <textarea
                    value={it.text ?? ''}
                    rows={2}
                    onChange={(e) => patch(deckId, id, { fields: { [`insights.${i}.text`]: e.target.value } })}
                    style={{ ...fieldStyle, resize: 'vertical', lineHeight: 1.5 }}
                  />
                  <AiRefineRow text={it.text ?? ''} slideType={slide.type} onResult={(t) => patch(deckId, id, { fields: { [`insights.${i}.text`]: t } })} />
                </label>
              ))}
            </div>
          </Section>
        )}

        {/* Recommendation cards — edit each box's title + description */}
        {slide.type === 'recommendation' && Array.isArray(s.recommendations) && (
          <Section label="Recommendation cards">
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {s.recommendations.map((r: any, i: number) => (
                <div key={i} style={{ display: 'flex', flexDirection: 'column', gap: 5, paddingBottom: 10, borderBottom: i < s.recommendations.length - 1 ? '1px solid #20232b' : 'none' }}>
                  <span style={{ fontSize: 10.5, color: '#7c828c' }}>Card {i + 1}{r.priority ? ` · ${r.priority}` : ''}</span>
                  <input
                    value={r.title ?? ''}
                    placeholder="Title"
                    onChange={(e) => patch(deckId, id, { fields: { [`recommendations.${i}.title`]: e.target.value } })}
                    style={fieldStyle}
                  />
                  <textarea
                    value={r.description ?? ''}
                    placeholder="Description"
                    rows={2}
                    onChange={(e) => patch(deckId, id, { fields: { [`recommendations.${i}.description`]: e.target.value } })}
                    style={{ ...fieldStyle, resize: 'vertical', lineHeight: 1.5 }}
                  />
                  <AiRefineRow text={r.description ?? ''} slideType={slide.type} onResult={(t) => patch(deckId, id, { fields: { [`recommendations.${i}.description`]: t } })} />
                </div>
              ))}
            </div>
          </Section>
        )}

        {/* Speaker notes — presenter-only, shown with the N key in present mode */}
        <Section label="Speaker notes">
          <textarea
            value={s.speakerNotes ?? ''}
            placeholder="Notes for the presenter…"
            rows={3}
            onChange={(e) => patch(deckId, id, { fields: { speakerNotes: e.target.value } })}
            style={{ ...fieldStyle, resize: 'vertical', lineHeight: 1.5 }}
          />
        </Section>
      </div>
    </div>
  )
}

// Inline AI refinement — Gamma-style "rewrite this text" in four registers.
const DIRECTIVES: [string, string][] = [
  ['rewrite', 'Rewrite'], ['executive', 'Executive'], ['analytical', 'Analytical'], ['simplify', 'Simplify'],
]

function AiRefineRow({ text, onResult, slideType }: { text: string; onResult: (t: string) => void; slideType: string }) {
  const [loading, setLoading] = useState<string | null>(null)
  const run = async (directive: string) => {
    if (!text?.trim() || loading) return
    setLoading(directive)
    try {
      const res = await presentationsApi.refineText({ text, directive, context: { slideType } })
      if (res.data?.text) onResult(res.data.text)
    } catch { /* leave text unchanged on failure */ } finally { setLoading(null) }
  }
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 4, marginTop: 5, flexWrap: 'wrap' }}>
      <Sparkles size={11} color={EDIT_ACCENT_SOFT} style={{ flexShrink: 0 }} />
      {DIRECTIVES.map(([d, label]) => (
        <button
          key={d}
          disabled={!!loading}
          onClick={() => run(d)}
          style={{
            display: 'flex', alignItems: 'center', gap: 3, fontSize: 10, padding: '3px 7px', borderRadius: 6, cursor: loading ? 'wait' : 'pointer',
            border: '1px solid #2c2f38', background: loading === d ? 'rgba(139,92,246,0.16)' : '#191b22', color: '#a9adb6',
          }}
        >
          {loading === d && <Loader2 size={9} className="animate-spin" />}
          {label}
        </button>
      ))}
    </div>
  )
}

function Section({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <div style={{ fontSize: 10, fontWeight: 700, letterSpacing: '0.08em', textTransform: 'uppercase', color: '#8b919b', marginBottom: 8 }}>{label}</div>
      {children}
    </div>
  )
}

function Btn({ children, onClick, disabled, danger }: { children: React.ReactNode; onClick: () => void; disabled?: boolean; danger?: boolean }) {
  return (
    <button onClick={onClick} disabled={disabled}
      style={{
        display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 5, padding: '8px 0', borderRadius: 8, fontSize: 12,
        cursor: disabled ? 'not-allowed' : 'pointer', opacity: disabled ? 0.4 : 1,
        border: `1px solid ${danger ? '#5a2b2b' : '#2a2d36'}`, background: '#14161c', color: danger ? '#f3a3a3' : '#cfd2d8',
      }}>
      {children}
    </button>
  )
}
