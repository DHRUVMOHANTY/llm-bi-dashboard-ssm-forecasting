'use client'

// Phase 62B — dedicated Root Cause layout (Phase 35 EntityRootCause). Previously packaged into
// the generic InsightSlide as four plain text cards; the structured attribution/chain/opportunity/
// recommendation data the engine already computed (entity_intelligence) sat unused. This composes
// that SAME already-computed object — no new reasoning — into a case-aware layout, and states
// honestly ("Why attribution is unavailable") instead of leaving blank space when the engine found
// no reliable single cause (diffuse / offsetting / below_noise).

import { motion } from 'framer-motion'
import { Search } from 'lucide-react'
import type { RootCauseSlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import { SlideAccentBar, SlideFooter } from './_chrome'
import { ConfidenceBadge } from '@/presentation_engine_v2/slide_composer/ConfidenceBadge'

interface Props {
  schema: RootCauseSlideSchema
  theme: SlideTheme
  ds: DesignSystem
  slideNumber: number
  totalSlides: number
}

const CASE_LABEL: Record<RootCauseSlideSchema['case'], string> = {
  stasis: 'Stasis',
  concentrated: 'Concentrated Cause',
  diffuse: 'Diffuse',
  offsetting: 'Offsetting',
  below_noise: 'Below Noise',
}

export function RootCauseSlide({ schema, theme: t, ds, slideNumber, totalSlides }: Props) {
  const rc = schema.rootCause
  const isConcentrated = schema.case === 'concentrated' && Boolean(rc.chain?.causes?.length)
  const isStasis = schema.case === 'stasis' && Boolean(rc.stasis)
  const isUnavailable = !isConcentrated && !isStasis
  const statements = schema.statements || []
  const lead = statements[0]
  const rest = statements.slice(1, 3)
  // Phase 62C — the case's own already-computed confidence (never recalculated): stasis carries
  // one confidence for the flat-trend call; a concentrated cause carries the chain's confidence.
  const caseConfidence = isStasis ? rc.stasis?.confidence : isConcentrated ? rc.chain?.confidence : null
  const confidencePct = typeof caseConfidence === 'number' ? Math.round(caseConfidence * 100) : null

  return (
    <div className="absolute inset-0 flex flex-col" style={{ backgroundColor: 'transparent' }}>
      <SlideAccentBar ds={ds} theme={t} />
      <div style={{ padding: `${ds.space.slideTop}px ${ds.space.heroPadX}px 0`, flexShrink: 0 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <Search size={22} style={{ color: t.accent }} />
          <h2 style={{ ...ds.type.h2, color: t.foreground }}>{schema.title}</h2>
          <span style={{
            ...ds.type.label, fontSize: 10, color: isUnavailable ? t.muted : t.accent,
            background: isUnavailable ? `${t.muted}1f` : `${t.accent}1c`,
            padding: '3px 10px', borderRadius: 999, textTransform: 'uppercase', letterSpacing: '0.06em',
          }}>
            {CASE_LABEL[schema.case]}
          </span>
          {typeof confidencePct === 'number' && (
            <ConfidenceBadge ds={ds} t={t} pct={confidencePct} />
          )}
        </div>
        <div style={{ marginTop: 14, width: 48, height: 3, background: t.accent, borderRadius: 2 }} />
      </div>

      <div className="flex-1" style={{ padding: `26px ${ds.space.heroPadX}px 0`, minHeight: 0, overflow: 'hidden' }}>
        <div style={{ display: 'flex', gap: 32 }}>
          {/* Left — the executive read */}
          <div style={{ flex: '0 0 48%', minWidth: 0 }}>
            {lead && (
              <motion.p
                initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4 }}
                style={{ ...ds.type.lead, color: t.foreground, lineHeight: 1.5 }}
              >
                {lead}
              </motion.p>
            )}
            {rest.length > 0 && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginTop: 18 }}>
                {rest.map((s, i) => (
                  <p key={i} style={{ ...ds.type.caption, color: t.muted, lineHeight: 1.6 }}>{s}</p>
                ))}
              </div>
            )}
          </div>

          {/* Right — case-dependent structured panel */}
          <div style={{ flex: '1 1 auto', minWidth: 0 }}>
            {isConcentrated && rc.chain && (
              <div style={{
                backgroundColor: t.surface, border: `1px solid ${t.border}`, borderRadius: ds.radius.md,
                padding: '18px 20px', boxShadow: ds.shadow.card,
              }}>
                <span style={{ ...ds.type.label, fontSize: 10, color: t.accent, display: 'block', marginBottom: 10 }}>
                  What Drove It
                </span>
                {rc.chain.causes.slice(0, 3).map((c, i) => (
                  <div key={i} style={{ marginBottom: i < rc.chain!.causes.length - 1 ? 12 : 0 }}>
                    <span style={{ ...ds.type.bodyStrong, color: t.foreground }}>{c.entity}</span>
                    <span style={{ ...ds.type.caption, color: t.muted }}> · {c.dimension}</span>
                    <p style={{ ...ds.type.caption, color: t.muted, marginTop: 4, lineHeight: 1.55 }}>
                      {c.behavior} — {c.contribution}
                    </p>
                  </div>
                ))}
              </div>
            )}

            {isStasis && rc.stasis && (
              <div style={{
                display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12,
              }}>
                {[
                  { label: 'Periods flat', value: String(rc.stasis.periods) },
                  { label: 'Mean', value: rc.stasis.mean.toLocaleString(undefined, { maximumFractionDigits: 0 }) },
                  { label: 'Variation', value: `±${(rc.stasis.cv * 100).toFixed(1)}%` },
                  { label: 'Net change', value: `${rc.stasis.net_growth_pct >= 0 ? '+' : ''}${rc.stasis.net_growth_pct.toFixed(1)}%` },
                ].map((s) => (
                  <div key={s.label} style={{
                    backgroundColor: t.surface, border: `1px solid ${t.border}`, borderRadius: ds.radius.md,
                    padding: '14px 16px',
                  }}>
                    <span style={{ ...ds.type.label, fontSize: 10, color: t.muted, display: 'block', marginBottom: 6 }}>
                      {s.label}
                    </span>
                    <span style={{ ...ds.type.h3, color: t.foreground }}>{s.value}</span>
                  </div>
                ))}
              </div>
            )}

            {isUnavailable && (
              <div style={{
                backgroundColor: `${t.muted}0d`, border: `1px solid ${t.border}`, borderRadius: ds.radius.md,
                padding: '18px 20px',
              }}>
                <span style={{ ...ds.type.label, fontSize: 10, color: t.muted, display: 'block', marginBottom: 8 }}>
                  Why Attribution Is Unavailable
                </span>
                <p style={{ ...ds.type.caption, color: t.foreground, opacity: 0.85, lineHeight: 1.6 }}>
                  {rc.attributions[0]?.note
                    || 'The movement is not concentrated in a single entity or driver — the data does not support naming one cause.'}
                </p>
              </div>
            )}
          </div>
        </div>

        {/* Opportunities / Recommendations — already-computed, honest-empty if none */}
        {(rc.opportunities.length > 0 || rc.recommendations.length > 0) && (
          <div style={{ display: 'flex', gap: 24, marginTop: 24 }}>
            {rc.opportunities.length > 0 && (
              <div style={{ flex: 1, minWidth: 0 }}>
                <span style={{ ...ds.type.label, fontSize: 10, color: t.success, display: 'block', marginBottom: 8 }}>
                  Opportunities
                </span>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {rc.opportunities.slice(0, 2).map((o, i) => (
                    <p key={i} style={{ ...ds.type.caption, color: t.foreground, opacity: 0.88, lineHeight: 1.55 }}>
                      <span style={{ fontWeight: 600 }}>{o.entity}</span> ({o.dimension}) — {o.evidence}
                    </p>
                  ))}
                </div>
              </div>
            )}
            {rc.recommendations.length > 0 && (
              <div style={{ flex: 1, minWidth: 0 }}>
                <span style={{ ...ds.type.label, fontSize: 10, color: t.accent, display: 'block', marginBottom: 8 }}>
                  Recommendations
                </span>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {rc.recommendations.slice(0, 2).map((r, i) => (
                    <p key={i} style={{ ...ds.type.caption, color: t.foreground, opacity: 0.88, lineHeight: 1.55 }}>
                      {r}
                    </p>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      <SlideFooter ds={ds} theme={t} slideNumber={slideNumber} totalSlides={totalSlides} />
    </div>
  )
}
