'use client'

// Type-safe dispatcher: maps slide.type → the correct slide component.
// Switch-case gives TypeScript full narrowing — each component receives the correct schema type.
// v2 — summary slide wired to SummarySlide (forced recompile 2026-06-01)

import { HeroSlide } from './HeroSlide'
import { KPISlide } from './KPISlide'
import { StatSlide } from './StatSlide'
import { ChartSlide } from './ChartSlide'
import { NarrativeSlide } from './NarrativeSlide'
import { ForecastSlide } from './ForecastSlide'
import { RecommendationSlide } from './RecommendationSlide'
import { InsightSlide } from './InsightSlide'
import { SummarySlide } from './SummarySlide'
import { DecisionSlide } from './DecisionSlide'
import { DecisionRecommendationSlide } from './DecisionRecommendationSlide'
import { DecisionEvidenceSlide } from './DecisionEvidenceSlide'
import { OutcomeScenariosSlide } from './OutcomeScenariosSlide'
import { ExecutionRoadmapSlide } from './ExecutionRoadmapSlide'
import { SectionSlide } from './SectionSlide'
import { ComparisonSlide } from './ComparisonSlide'
import { TimelineSlide } from './TimelineSlide'
import { QuoteSlide } from './QuoteSlide'
import { RiskSlide } from './RiskSlide'
import { OpportunitySlide } from './OpportunitySlide'
import { RootCauseSlide } from './RootCauseSlide'
import type { SlideSchema, SummarySlideSchema } from '@/shared/schema_types/presentation'
import type { SlideTheme } from '@/presentation_engine_v2/themes'
import type { DesignSystem } from '@/presentation_engine_v2/design_system'
import { resolveSlideVisual } from '@/presentation_engine_v2/visual_cognition'
import { CinematicBackground } from '@/shared/backgrounds/CinematicBackground'
import { resolveSlideBackground } from '@/presentation_engine_v2/backgrounds/resolveSlideBackground'
import { slideThemeVars } from './slideThemeVars'

// Slide types where a one-line "so what" caption adds meaning: a number is evidence the
// viewer must be told how to read. Prose slides are excluded — they already carry their own
// point. (DS V3 de-templating — see takeaway band below.)
// Phase 62B: 'chart'/'forecast' were dropped from this set — they now compose their own
// Business Implication / Recommendation panels directly in-body (ChartSlide/ForecastSlide via
// slide_composer), using the SAME `narrative.implication`/`.action` fields this band reads.
// Keeping both would stamp the identical sentence twice on one slide.
const EVIDENCE_SLIDES = new Set<SlideSchema['type']>(['kpi', 'stat'])

interface SlideRendererProps {
  slide: SlideSchema
  theme: SlideTheme
  ds: DesignSystem
  slideNumber: number
  totalSlides: number
}

export function SlideRenderer({ slide, theme, ds, slideNumber, totalSlides }: SlideRendererProps) {
  const shared = { theme, ds, slideNumber, totalSlides }
  // Per-slide visual cognition — derived from the slide's backend visual intent.
  const vis = resolveSlideVisual(slide.visualIntent, ds, theme)
  const bg = resolveSlideBackground(theme, vis, ds.chrome.backdrop)

  const content = (() => {
    switch (slide.type) {
      case 'hero':           return <HeroSlide schema={slide} vis={vis} {...shared} />
      case 'kpi':            return <KPISlide schema={slide} vis={vis} {...shared} />
      case 'stat':           return <StatSlide schema={slide} vis={vis} {...shared} />
      case 'chart':          return <ChartSlide schema={slide} vis={vis} {...shared} />
      case 'narrative':      return <NarrativeSlide schema={slide} {...shared} />
      case 'forecast':       return <ForecastSlide schema={slide} vis={vis} {...shared} />
      case 'recommendation': return <RecommendationSlide schema={slide} {...shared} />
      case 'insight':        return <InsightSlide schema={slide} {...shared} />
      case 'summary':        return <SummarySlide schema={slide as SummarySlideSchema} {...shared} />
      case 'decision':       return <DecisionSlide schema={slide} {...shared} />
      case 'decisionRecommendation': return <DecisionRecommendationSlide schema={slide} {...shared} />
      case 'decisionEvidence': return <DecisionEvidenceSlide schema={slide} {...shared} />
      case 'outcomeScenarios': return <OutcomeScenariosSlide schema={slide} {...shared} />
      case 'executionRoadmap': return <ExecutionRoadmapSlide schema={slide} {...shared} />
      case 'comparison':     return <ComparisonSlide schema={slide} {...shared} />
      case 'timeline':       return <TimelineSlide schema={slide} {...shared} />
      case 'quote':          return <QuoteSlide schema={slide} {...shared} />
      case 'risk':           return <RiskSlide schema={slide} {...shared} />
      case 'opportunity':    return <OpportunitySlide schema={slide} {...shared} />
      case 'rootCause':      return <RootCauseSlide schema={slide} {...shared} />
      case 'section':        return <SectionSlide schema={slide as never} {...shared} />
      default:               return <FallbackSlide title={(slide as SlideSchema & { type: string }).type} type="unknown" theme={theme} />
    }
  })()

  // DS V3 — the "so what / action" takeaway is a chart caption, not a costume worn by every
  // slide. It earns its place only on EVIDENCE slides (a bare chart / number / forecast needs a
  // verbal point); narrative, insight, recommendation and decision slides already state their
  // implication in prose, so stamping the same band on them was the template tell. The style
  // register (ds.chrome) decides whether the band exists at all — a sparse keynote carries none.
  const narrative = (slide as { narrative?: { implication?: string; action?: string } }).narrative
  const showTakeaway = ds.chrome.takeaway === 'band'
    && EVIDENCE_SLIDES.has(slide.type)
    && !!narrative && !!(narrative.implication || narrative.action)

  // Cinematic backdrop sits behind every slide; the slide itself renders transparent.
  return (
    <div className="absolute inset-0">
      <CinematicBackground spec={bg} />
      {/* Scope the semantic Tailwind tokens to THIS slide's theme so embedded token-class
          components (DecisionLayerPanel, LeadershipDecisionCard, …) inherit the slide's colors
          instead of the global app theme — otherwise a light slide shows app-dark white text. */}
      <div className="absolute inset-0" style={{ zIndex: 1, ...slideThemeVars(theme) }}>{content}</div>
      {showTakeaway && (
        <div className="absolute left-0 right-0 bottom-0" style={{ zIndex: 2 }}>
          <div style={{
            background: `linear-gradient(to top, ${theme.background}f5, ${theme.background}d9 52%, transparent)`,
            padding: `${ds.space.stackLg + 10}px ${ds.space.slidePadX}px ${Math.max(16, ds.space.slideBottom - 4)}px`,
          }}>
            <div style={{ display: 'flex', gap: 16, alignItems: 'flex-start', maxWidth: 920 }}>
              {/* a single accent rule — the editorial "this is the takeaway" mark */}
              <div style={{
                width: 3, alignSelf: 'stretch', minHeight: 26, borderRadius: 2,
                background: theme.accent, flexShrink: 0, marginTop: 3,
              }} />
              <div style={{ minWidth: 0 }}>
                {narrative!.implication && (
                  <p style={{ ...ds.type.bodyStrong, color: theme.foreground, margin: 0, lineHeight: 1.45 }}>
                    {narrative!.implication}
                  </p>
                )}
                {narrative!.action && (
                  <p style={{ ...ds.type.caption, color: theme.muted, marginTop: 7 }}>
                    <span style={{ ...ds.type.label, color: theme.accent, marginRight: 9 }}>Action</span>
                    {narrative!.action}
                  </p>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

function FallbackSlide({ title, type, theme: t }: { title: string; type: string; theme: SlideTheme }) {
  return (
    <div
      className="absolute inset-0 flex flex-col items-center justify-center"
      style={{ backgroundColor: t.background, border: `2px dashed ${t.border}` }}
    >
      <span style={{ fontFamily: t.fontBody, fontSize: 13, color: t.muted, marginBottom: 8 }}>
        Slide type: <code style={{ color: t.accent }}>{type}</code>
      </span>
      <span style={{ fontFamily: t.fontHeading, fontSize: 20, color: t.foreground }}>{title}</span>
    </div>
  )
}
