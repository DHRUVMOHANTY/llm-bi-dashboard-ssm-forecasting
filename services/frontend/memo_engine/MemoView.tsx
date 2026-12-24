'use client'

// ── Executive Memo renderer (Phase 19 · multi-surface) ────────────────────────────
// A premium one-page narrative document generated from the same cognition as decks and
// dashboards. Editorial layout: serif display headings, an accent rule, a metrics strip,
// findings, recommendations and an outlook callout. Consulting-memo / Gamma-doc feel.

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { ArrowLeft, ArrowUpRight, ArrowDownRight, TrendingUp, Sparkles, Loader2 } from 'lucide-react'
import { memoApi, type MemoSchema } from '@/shared/utilities/api'
import { DecisionLayerPanel } from '@/shared/decision/DecisionLayerPanel'
import { GovernanceNotice } from '@/shared/governance/GovernanceNotice'
import { ErrorState } from '@/shared/ui/States'
import { ThesisBanner, type StoryThesis } from '@/shared/story/ThesisBanner'

// Aurora data semantics — calmer, ink-paired tones for an editorial board document
// (not the neon Tailwind-400s). Color = meaning: positive / negative / caution / neutral.
const SEVERITY: Record<string, string> = {
  positive: '#15803D', negative: '#B42318', warning: '#B45309', info: '#586173',
}

export function MemoView({ id }: { id: string }) {
  const router = useRouter()
  const [memo, setMemo] = useState<MemoSchema | null>(null)
  const [error, setError] = useState<unknown>(null)

  const load = () => {
    setError(null)
    memoApi.get(id).then((r) => setMemo(r.data)).catch((e) => setError(e))
  }
  useEffect(load, [id])

  if (error) return (
    <ErrorState
      error={error}
      title="Memo not found"
      onRetry={load}
      hint={`GET /api/memo/${id}`}
    />
  )
  if (!memo) return <Centered><Loader2 size={18} className="animate-spin" /> Loading memo…</Centered>

  // DS V3 — the Boardroom editorial register: a deep, ink-paired teal (the Boardroom Light
  // accent) rather than the DS v2 indigo. With the Fraunces masthead this reads as a
  // consulting / board memo, not an "AI app" document. One restrained accent throughout.
  const accent = '#0c5b52'

  return (
    <div className="flex-1 min-h-0 overflow-auto bg-background">
      {/* Toolbar — solid (Aurora: no decorative glass; a document chrome, not a glass bar). */}
      <div className="sticky top-0 z-10 flex items-center gap-3 px-5 h-12 border-b border-border bg-background">
        <button onClick={() => router.push('/studio')} className="flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground">
          <ArrowLeft size={14} /> Studio
        </button>
        <span className="ml-auto inline-flex items-center gap-1.5 text-[11px] px-2 py-0.5 rounded-full border"
          style={{ borderColor: `${accent}55`, color: accent, background: `${accent}14` }}>
          <Sparkles size={11} /> {(memo.archetype || '').replace('_', ' ')} memo
        </span>
      </div>

      {/* Document */}
      <article className="max-w-[760px] mx-auto px-8 py-12">
        {/* Governance gate — quarantine banner when the package failed the consistency gate. */}
        <GovernanceNotice schema={memo as unknown as { quarantined?: boolean }} className="mb-6" />
        {/* Masthead — letterhead rule + register, serif title, accent rule. */}
        <div className="mb-9">
          <div className="flex items-center justify-between border-t-2 pt-2.5 mb-7"
               style={{ borderColor: accent }}>
            <span className="text-[10.5px] font-semibold uppercase tracking-[0.22em]" style={{ color: accent }}>
              Executive Brief
            </span>
            <span className="text-[10.5px] uppercase tracking-[0.18em] text-muted-foreground/60">
              Confidential
            </span>
          </div>
          <h1 className="text-[2.5rem] leading-[1.08] font-bold text-foreground tracking-[-0.01em]"
              style={{ fontFamily: "'Fraunces', Georgia, serif" }}>
            {memo.title}
          </h1>
          <div className="mt-4 h-[3px] w-16 rounded-full" style={{ background: accent }} />
          <p className="mt-3 text-[13px] text-muted-foreground">{memo.subtitle}</p>
        </div>

        {/* Phase 45 — the canonical executive thesis; the memo leads on "why it matters". */}
        {(memo as unknown as { storyThesis?: StoryThesis }).storyThesis && (
          <div className="mb-9">
            <ThesisBanner thesis={(memo as unknown as { storyThesis?: StoryThesis }).storyThesis} />
          </div>
        )}

        {/* Executive summary — DS V4: a true editorial lead (larger, generous leading),
            no side-stripe rail. The opening paragraph earns emphasis through type, not a border. */}
        <p className="text-[17px] leading-[1.75] text-foreground mb-9 max-w-[68ch]">
          {memo.summary}
        </p>

        {/* Phase 29B.4 — decision-first: briefing/drivers/risks/recommendations/forecast lead;
            the metrics table is demoted below as supporting evidence. */}
        <DecisionLayerPanel decision={memo.decisionLayer} />

        {/* Phase 31.2 S6 — the board-ready briefing: six reasoned sections, each Observation →
            Explanation → Implication. This is the memo's substance; metrics become evidence below.
            Sections with no substantive paragraphs are collapsed so no empty headers render. */}
        {memo.sections && memo.sections.length > 0 && (
          <div className="mb-10">
            {memo.sections
              .filter((sec) => sec.paragraphs && sec.paragraphs.some((p) => p && p.trim()))
              .map((sec, i) => (
                <section key={i} className="mb-7">
                  <h2 className="text-[15px] font-bold tracking-tight mb-2 text-foreground"
                      style={{ fontFamily: "'Fraunces', Georgia, serif" }}>
                    {sec.title}
                  </h2>
                  {sec.paragraphs
                    .filter((p) => p && p.trim())
                    .map((p, j) => (
                      <p key={j} className="text-[13.5px] leading-relaxed text-foreground/85 mb-2.5">{p}</p>
                    ))}
                </section>
              ))}
            {memo.wordCount != null && (
              <p className="text-[10.5px] tracking-[-0.005em] text-muted-foreground/50 mt-1">
                <span className="tabular-nums">{memo.wordCount}</span> words · board briefing
              </p>
            )}
          </div>
        )}

        {/* Metrics strip */}
        {memo.metrics && memo.metrics.length > 0 && (
          <div className="grid gap-3 mb-10" style={{ gridTemplateColumns: `repeat(${Math.min(memo.metrics.length, 4)}, minmax(0,1fr))` }}>
            {memo.metrics.slice(0, 4).map((m) => {
              const up = (m.change ?? 0) >= 0
              return (
                <div key={m.label} className="rounded-xl border border-border bg-card/40 p-3">
                  <div className="text-[10.5px] tracking-[-0.005em] text-muted-foreground/70 truncate">{m.label}</div>
                  <div className="text-[1.4rem] font-semibold text-foreground mt-1 leading-none tabular-nums"
                       style={{ fontFamily: 'var(--font-mono)', letterSpacing: '-0.01em' }}>{m.value}</div>
                  {m.change != null && (
                    <div className="flex items-center gap-0.5 text-[11px] mt-1.5 tabular-nums" style={{ color: up ? SEVERITY.positive : SEVERITY.negative }}>
                      {up ? <ArrowUpRight size={12} /> : <ArrowDownRight size={12} />}{Math.abs(m.change).toFixed(1)}%
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}

        {/* What the data shows */}
        {memo.highlights && memo.highlights.length > 0 && (
          <Section title="What the data shows" accent={accent}>
            <ul className="space-y-3">
              {memo.highlights.map((h, i) => (
                <li key={i} className="flex gap-3">
                  <span className="mt-1.5 w-2 h-2 rounded-full shrink-0" style={{ background: SEVERITY[h.severity] ?? SEVERITY.info }} />
                  <div>
                    <div className="text-[13.5px] font-semibold text-foreground">{h.title}</div>
                    {h.detail && h.detail.trim() && (
                      <div className="text-[12.5px] text-muted-foreground leading-snug">{h.detail}</div>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          </Section>
        )}

        {/* Recommended actions */}
        {memo.recommendations && memo.recommendations.length > 0 && (
          <Section title="Recommended actions" accent={accent}>
            <ol className="space-y-3">
              {memo.recommendations.map((r, i) => (
                <li key={i} className="flex gap-3">
                  <span className="w-6 h-6 rounded-lg flex items-center justify-center text-[12px] font-semibold shrink-0"
                        style={{ background: `${accent}1f`, color: accent }}>{i + 1}</span>
                  <div>
                    <div className="text-[13.5px] font-semibold text-foreground">{r.title}</div>
                    {r.detail && r.detail.trim() && (
                      <div className="text-[12.5px] text-muted-foreground leading-snug">{r.detail}</div>
                    )}
                  </div>
                </li>
              ))}
            </ol>
          </Section>
        )}

        {/* Outlook */}
        {memo.outlook && (
          <div className="rounded-xl p-4 mb-10 flex gap-3" style={{ background: `${accent}12`, border: `1px solid ${accent}33` }}>
            <TrendingUp size={18} style={{ color: accent }} className="shrink-0 mt-0.5" />
            <div>
              <div className="text-[12px] font-semibold tracking-[-0.005em] mb-1" style={{ color: accent }}>Outlook</div>
              <p className="text-[13px] text-foreground/85 leading-relaxed">{memo.outlook}</p>
            </div>
          </div>
        )}

        <div className="pt-6 border-t border-border text-[11px] text-muted-foreground/60">{memo.footer}</div>
      </article>
    </div>
  )
}

function Section({ title, accent, children }: { title: string; accent: string; children: React.ReactNode }) {
  return (
    <section className="mb-9">
      {/* DS V4: a real editorial subhead (serif, sentence case) — not an uppercase tracked eyebrow. */}
      <h2 className="text-[19px] font-semibold text-foreground tracking-[-0.01em] mb-3"
          style={{ fontFamily: "'Fraunces', Georgia, serif" }}>
        {title}
      </h2>
      {children}
    </section>
  )
}

function Centered({ children }: { children: React.ReactNode }) {
  return <div className="flex-1 flex items-center justify-center gap-2 text-sm text-muted-foreground">{children}</div>
}
