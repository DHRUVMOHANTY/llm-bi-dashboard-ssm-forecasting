'use client'

// ── Phase 45 · Executive Thesis banner ─────────────────────────────────────────────
// The ONE canonical thesis, rendered as the opening spine of every surface. The headline +
// business consequence are identical across dashboard / memo / presentation (Rule 3-4); only the
// LEAD changes by surface role: dashboard answers "what is happening" (state, numbers), the memo
// "why it matters" (interpretation), the presentation "what should we do" (action). Driven purely
// by the governed `storyThesis` the backend stamps — this component invents nothing.

export type StoryThesis = {
  headline: string
  situation?: { currentState: string; trendState: string; confidence: number } | null
  supportingPoints?: string[]
  businessConsequence?: string | null
  confidence?: number
  whatIsHappening?: string | null
  whyItMatters?: string | null
  whatToDo?: string | null
  lead?: 'whatIsHappening' | 'whyItMatters' | 'whatToDo'
}

const LEAD_META: Record<string, { kicker: string; tone: string }> = {
  whatIsHappening: { kicker: 'What is happening', tone: '#0c5b52' },
  whyItMatters: { kicker: 'Why it matters', tone: '#7c3aed' },
  whatToDo: { kicker: 'What we should do', tone: '#b45309' },
}

const TREND_META: Record<string, { label: string; color: string }> = {
  growing: { label: 'Growing', color: '#059669' },
  declining: { label: 'Declining', color: '#dc2626' },
  volatile: { label: 'Volatile', color: '#b45309' },
  stable: { label: 'Stable', color: '#475569' },
}

export function ThesisBanner({
  thesis,
  variant = 'light',
}: {
  thesis?: StoryThesis | null
  variant?: 'light' | 'dark'
}) {
  if (!thesis || !thesis.headline) return null
  const lead = thesis.lead || 'whatIsHappening'
  const meta = LEAD_META[lead] || LEAD_META.whatIsHappening
  const leadText = (thesis[lead] as string | undefined) || thesis.situation?.currentState || thesis.headline
  const trend = thesis.situation?.trendState
  const trendMeta = trend ? TREND_META[trend] : undefined
  const conf = Math.round((thesis.confidence ?? thesis.situation?.confidence ?? 0) * 100)
  const dark = variant === 'dark'

  return (
    <section
      aria-label="Executive thesis"
      style={{
        // DS V4: full hairline border, no side-stripe (the AI tell). The narrative role is
        // signalled by the coloured kicker below, not a coloured rail.
        border: `1px solid ${dark ? 'rgba(255,255,255,0.12)' : '#e8eaed'}`,
        borderRadius: 14,
        padding: '18px 22px',
        background: dark ? 'rgba(255,255,255,0.04)' : '#ffffff',
        boxShadow: dark ? 'none' : '0 1px 2px rgba(16,24,40,0.04)',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
        <span
          style={{
            fontSize: 11, fontWeight: 700, letterSpacing: '0.08em', textTransform: 'uppercase',
            color: meta.tone,
          }}
        >
          {meta.kicker}
        </span>
        {trendMeta && (
          <span style={{
            fontSize: 11, fontWeight: 600, padding: '2px 8px', borderRadius: 999,
            color: trendMeta.color, background: `${trendMeta.color}14`,
          }}>
            {trendMeta.label}
          </span>
        )}
        {conf > 0 && (
          <span style={{
            fontSize: 11, fontWeight: 600, padding: '2px 8px', borderRadius: 999, marginLeft: 'auto',
            color: dark ? '#cbd5e1' : '#64748b', background: dark ? 'rgba(255,255,255,0.06)' : '#f1f5f9',
          }}>
            {conf}% confidence
          </span>
        )}
      </div>

      <h2 style={{
        margin: '10px 0 0', fontSize: 22, lineHeight: 1.25, fontWeight: 700,
        color: dark ? '#f8fafc' : '#0f172a', letterSpacing: '-0.01em',
      }}>
        {thesis.headline}
      </h2>

      {leadText && leadText !== thesis.headline && (
        <p style={{ margin: '8px 0 0', fontSize: 15, lineHeight: 1.55, color: dark ? '#cbd5e1' : '#334155' }}>
          {leadText}
        </p>
      )}

      {thesis.businessConsequence && thesis.businessConsequence !== leadText && (
        <p style={{
          margin: '10px 0 0', fontSize: 13.5, lineHeight: 1.5, fontStyle: 'italic',
          color: dark ? '#94a3b8' : '#64748b',
        }}>
          So what: {thesis.businessConsequence}
        </p>
      )}

      {Array.isArray(thesis.supportingPoints) && thesis.supportingPoints.length > 0 && (
        <ul style={{ margin: '12px 0 0', paddingLeft: 0, listStyle: 'none', display: 'grid', gap: 5 }}>
          {thesis.supportingPoints.slice(0, 3).map((p, i) => (
            <li key={i} style={{
              fontSize: 12.5, lineHeight: 1.5, color: dark ? '#94a3b8' : '#475569',
              paddingLeft: 14, position: 'relative',
            }}>
              <span style={{ position: 'absolute', left: 0, color: meta.tone }}>·</span>
              {p}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
