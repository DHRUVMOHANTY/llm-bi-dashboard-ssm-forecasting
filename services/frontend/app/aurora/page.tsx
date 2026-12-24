'use client'

// ── Aurora Design Language V5 · primitive showcase ───────────────────────────────
// Isolated preview route. Renders the new primitives in both registers so the
// language can be approved before any product page adopts it. Touches nothing else.

import React, { useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { APP, STAGE, DATA, FONT, type AuroraRamp } from '@/shared/aurora/tokens'
import { Figure, Delta, Tag, Button, Kpi } from '@/shared/aurora/primitives'
import { useDebug } from '@/shared/utilities/debug'

const SPARK = [32, 36, 40, 38, 44, 52, 49, 58, 63, 60, 66, 71]
const ROWS: [string, number, number, number][] = [
  ['North America', 9708245, 412050, 38.4],
  ['Europe', 6240118, 287430, 35.1],
  ['Asia Pacific', 4122386, 198770, 31.9],
  ['Latin America', 2884901, 121540, 29.6],
  ['Middle East', 1466520, 64210, 27.3],
]

function Eyebrow({ children, r }: { children: React.ReactNode; r: AuroraRamp }) {
  return (
    <div style={{ fontFamily: FONT.ui, fontSize: 12, fontWeight: 600, color: r.ink500, marginBottom: 14, letterSpacing: '-0.005em' }}>
      {children}
    </div>
  )
}

function Section({ title, children, r }: { title: string; children: React.ReactNode; r: AuroraRamp }) {
  return (
    <section style={{ marginBottom: 48 }}>
      <Eyebrow r={r}>{title}</Eyebrow>
      {children}
    </section>
  )
}

export default function AuroraShowcase() {
  const r = APP
  // Dev-only preview route: in production (no debug flag) it isn't exposed — send visitors home.
  const debug = useDebug()
  const router = useRouter()
  useEffect(() => { if (!debug) router.replace('/') }, [debug, router])
  if (!debug) return null
  return (
    <main style={{ flex: 1, overflow: 'auto', background: r.paper, color: r.ink900 }}>
      <div style={{ maxWidth: 1080, margin: '0 auto', padding: '56px 40px 96px' }}>

        {/* Masthead */}
        <header style={{ borderBottom: `1px solid ${r.hairline}`, paddingBottom: 28, marginBottom: 44 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <div style={{ width: 10, height: 10, borderRadius: 3, background: r.accent }} />
            <span style={{ fontFamily: FONT.ui, fontSize: 13, fontWeight: 600, color: r.ink500 }}>Aurora · Design Language V5</span>
          </div>
          <h1 style={{ fontFamily: FONT.display, fontSize: 48, lineHeight: 1.05, letterSpacing: '-0.02em', margin: '18px 0 0', color: r.ink900 }}>
            The instrument an executive trusts.
          </h1>
          <p style={{ fontFamily: FONT.ui, fontSize: 16, lineHeight: 1.6, color: r.ink500, margin: '14px 0 0', maxWidth: '62ch' }}>
            One spine — type, spacing, a single accent, tabular numerics — across a light-ink working app and a dark cinematic stage. Authority through restraint and precision, not decoration.
          </p>
        </header>

        {/* Color */}
        <Section title="Color · ink-forward, one accent, color is meaning" r={r}>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
            {([['Paper', r.paper], ['Surface', r.surface], ['Ink 900', r.ink900], ['Ink 700', r.ink700], ['Ink 500', r.ink500], ['Ink 300', r.ink300], ['Hairline', r.hairline]] as [string, string][]).map(([n, c]) => (
              <Swatch key={n} name={n} color={c} r={r} />
            ))}
            <Swatch name="Aurora Teal" color={r.accent} r={r} accent />
            <Swatch name="Positive" color={DATA.positive} r={r} />
            <Swatch name="Negative" color={DATA.negative} r={r} />
            <Swatch name="Caution" color={DATA.caution} r={r} />
          </div>
        </Section>

        {/* Typography + numeric system */}
        <Section title="Typography · three voices + the numeric system" r={r}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 28, alignItems: 'start' }}>
            <div style={{ border: `1px solid ${r.hairline}`, borderRadius: 12, padding: 22, background: r.surface }}>
              <div style={{ fontFamily: FONT.display, fontSize: 28, letterSpacing: '-0.02em', color: r.ink900 }}>Fraunces — editorial</div>
              <div style={{ fontFamily: FONT.ui, fontSize: 15, lineHeight: 1.6, color: r.ink700, marginTop: 10 }}>
                Inter — the interface voice. Sentence case, weight for hierarchy, never uppercase eyebrows.
              </div>
              <div style={{ fontFamily: FONT.num, fontSize: 15, color: r.ink500, marginTop: 10 }}>JetBrains Mono — 0123456789 numerics</div>
            </div>
            <div style={{ border: `1px solid ${r.hairline}`, borderRadius: 12, padding: 22, background: r.surface }}>
              <div style={{ fontFamily: FONT.ui, fontSize: 12, fontWeight: 600, color: r.ink500, marginBottom: 12 }}>Tabular alignment — digits never shift</div>
              {[1191243000, 1402887, 35.2, 286401].map((v, i) => (
                <div key={i} style={{ display: 'flex', justifyContent: 'space-between', padding: '7px 0', borderTop: i ? `1px solid ${r.hairline}` : undefined }}>
                  <span style={{ fontFamily: FONT.ui, fontSize: 13, color: r.ink500 }}>{['Revenue', 'Orders', 'Margin', 'Profit'][i]}</span>
                  <Figure value={v} kind={['currency', 'count', 'percent', 'currency'][i] as any} compact={i !== 2} size={15} />
                </div>
              ))}
            </div>
          </div>
        </Section>

        {/* Buttons + Tags */}
        <Section title="Controls · solid accent, no gradients · monochrome tags" r={r}>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center', marginBottom: 18 }}>
            <Button kind="primary">New analysis</Button>
            <Button kind="secondary">Connect a source</Button>
            <Button kind="ghost">Cancel</Button>
            <Button kind="destructive">Delete</Button>
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
            <Tag>5 numeric</Tag>
            <Tag>2 temporal</Tag>
            <Tag>1 categorical</Tag>
            <Tag tone="positive">Ready</Tag>
            <Tag tone="negative">High risk</Tag>
            <Tag tone="caution">Review</Tag>
            <Tag tone="accent">Forecast-ready</Tag>
          </div>
        </Section>

        {/* KPI hierarchy — app register */}
        <Section title="KPI hierarchy · one focal metric, the rest support" r={r}>
          <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1.35fr) minmax(0,2.4fr)', gap: 12, alignItems: 'stretch' }}>
            <div style={{ minHeight: 132 }}>
              <Kpi label="Revenue" value={1191243000} kind="currency" compact delta={17.7} spark={SPARK} variant="lead" />
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0,1fr))', gap: 12, gridAutoRows: '1fr' }}>
              <Kpi label="Order count" value={1402887} compact delta={16.5} />
              <Kpi label="Gross margin" value={35.2} kind="percent" delta={-0.9} />
              <Kpi label="Active customers" value={1040000} compact delta={17.3} />
            </div>
          </div>
        </Section>

        {/* Dense table — data tier */}
        <Section title="Table · the dense data tier, decimal-aligned numerics" r={r}>
          <div style={{ border: `1px solid ${r.hairline}`, borderRadius: 12, overflow: 'hidden', background: r.surface }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: FONT.ui }}>
              <thead>
                <tr>
                  {['Region', 'Revenue', 'Orders', 'Margin', 'Trend'].map((h, i) => (
                    <th key={h} style={{
                      textAlign: i === 0 ? 'left' : 'right', fontSize: 12, fontWeight: 600, color: r.ink500,
                      padding: '11px 18px', borderBottom: `1px solid ${r.hairline}`,
                    }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {ROWS.map(([region, rev, ord, mar], i) => (
                  <tr key={region} style={{ borderTop: i ? `1px solid ${r.hairline}` : undefined }}>
                    <td style={{ padding: '10px 18px', fontSize: 13, color: r.ink900, fontWeight: 500 }}>{region}</td>
                    <td style={{ padding: '10px 18px', textAlign: 'right' }}><Figure value={rev} kind="currency" compact size={13} /></td>
                    <td style={{ padding: '10px 18px', textAlign: 'right' }}><Figure value={ord} compact size={13} /></td>
                    <td style={{ padding: '10px 18px', textAlign: 'right' }}><Figure value={mar} kind="percent" size={13} /></td>
                    <td style={{ padding: '10px 18px', textAlign: 'right' }}><Delta value={mar - 32} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>

        {/* Stage register — dark, same spine */}
        <Section title="Stage register · same spine, dark cinematic" r={r}>
          <div style={{ background: STAGE.paper, borderRadius: 16, padding: 36, border: `1px solid ${STAGE.hairline}` }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 22 }}>
              <div style={{ width: 8, height: 8, borderRadius: 2, background: STAGE.accent }} />
              <span style={{ fontFamily: FONT.ui, fontSize: 12, fontWeight: 600, color: STAGE.ink500 }}>Presentation · Growth Story</span>
            </div>
            <div style={{ fontFamily: FONT.display, fontSize: 36, letterSpacing: '-0.02em', color: STAGE.ink900, marginBottom: 24 }}>
              Revenue crossed a billion.
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1.35fr) minmax(0,2.4fr)', gap: 12, alignItems: 'stretch' }}>
              <div style={{ minHeight: 128 }}>
                <Kpi label="Revenue" value={1191243000} kind="currency" compact delta={17.7} spark={SPARK} variant="lead" register="stage" />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0,1fr))', gap: 12, gridAutoRows: '1fr' }}>
                <Kpi label="Order count" value={1402887} compact delta={16.5} register="stage" />
                <Kpi label="Gross margin" value={35.2} kind="percent" delta={-0.9} register="stage" />
                <Kpi label="Active customers" value={1040000} compact delta={17.3} register="stage" />
              </div>
            </div>
          </div>
        </Section>

      </div>
    </main>
  )
}

function Swatch({ name, color, r, accent }: { name: string; color: string; r: AuroraRamp; accent?: boolean }) {
  return (
    <div style={{ width: 116 }}>
      <div style={{ height: 56, borderRadius: 10, background: color, border: `1px solid ${r.hairline}`, boxShadow: accent ? `0 0 0 3px ${r.accentSoft}` : undefined }} />
      <div style={{ fontFamily: FONT.ui, fontSize: 12, fontWeight: 600, color: r.ink700, marginTop: 7 }}>{name}</div>
      <div style={{ fontFamily: FONT.num, fontSize: 11, color: r.ink300 }}>{color}</div>
    </div>
  )
}
