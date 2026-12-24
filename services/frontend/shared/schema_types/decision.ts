// Phase 29B.4 — Decision-First Consumption schema.
// One canonical block attached by every surface (dashboard / memo / presentation). The frontend
// renders it decision-first: Briefing → Drivers → Risks → Recommendations → Forecast, with KPIs
// demoted below as supporting evidence. The backend creates this from existing intelligence only.

export interface DecisionBriefingSchema {
  summary: string
  keyTakeaways: string[]   // ≤5, each: what happened + why it matters
  confidence: number
}

export interface DriverCardSchema {
  title: string
  type: string             // growth | decline | concentration | dependency | volume | rate
  contributionPct: number | null
  direction: string        // positive | negative
  confidence: number | null
  evidence: string
  metric?: string | null
  dimensionValue?: string | null
}

export interface RiskCardSchema {
  title: string
  type: string
  severity: number | null
  severityLabel: string    // low | moderate | high
  confidence: number | null
  impact: string
  timeframe: string
  evidence: string[]
  metric?: string | null
}

export interface RecommendationCardSchema {
  title: string
  type: string
  action: string
  rationale: string
  expectedImpact: string
  urgency: string          // low | moderate | high | critical
  confidence: number | null
  metric?: string | null
  supportingDrivers: string[]
  supportingRisks: string[]
  supportingForecasts: string[]
}

export interface ForecastOutlookSchema {
  metric: string
  statement: string        // leads with the implication ("Revenue is projected to grow 14%…")
  growthPct: number | null
  horizon: number | null
  confidence: number | null
  confidenceLabel: string | null
  scenarioRange: { best: number; worst: number; text: string } | null
}

// Phase 37 — the Leadership Decision card. Elaborates the canonical decision into a single
// recommended action with its cost of inaction, confidence, downside and supporting evidence.
export interface LeadershipDecisionSchema {
  recommendedAction: string
  why: string
  expectedImpact: string
  expectedDownside: string
  costOfInaction: string
  confidence: number | null
  confidenceLabel: string   // Low | Moderate | High
  impact: string            // Low | Moderate | High
  urgency: string           // low | moderate | high | critical
  supportingEvidence: string[]
  alternativeAction: string
  sufficient: boolean       // false → "Insufficient evidence for a high-confidence recommendation."
  score: number | null
  opportunities: {
    entity: string; dimension: string; opportunityScore: number; ranking: number; reason: string
    confidence: number
  }[]
  // Phase 37.5 — traceability (populated by the evidence graph)
  evidenceCount?: number
  evidenceChain?: string[]
  evidenceItems?: string[]
  traceabilityScore?: number
  confidenceTraceability?: ConfidenceTraceabilitySchema
  challenge?: DecisionChallengeSchema
  // Phase 38 — outcome modeling (populated by the outcome model)
  expectedOutcome?: string
  timeHorizon?: string
  outcomeScenarios?: { best: string; base: string; worst: string; uncertain?: boolean }
  inactionExpansion?: string[]
  executiveQuestions?: Record<string, string>
  // Phase 39 — execution plan (populated by the execution planner)
  actionPlan?: ActionPlanSchema
  // v1.2 Task 4/8 — confidence explainability: level + reasons + evidence strength +
  // how-to-improve, and the full what/why/evidence/impact/risk/data-limitations chain.
  confidenceExplanation?: ConfidenceExplanationSchema
  explainabilityCard?: ExplainabilityCardSchema
}

export interface ConfidenceExplanationSchema {
  score: number | null
  label: string
  reasons: string[]
  evidenceStrength: { factor: string; score: number; level: string }[]
  howToImprove: string[]
}

export interface ExplainabilityCardSchema {
  whatHappened: string
  why: string
  evidence: string[]
  confidence: ConfidenceExplanationSchema
  businessImpact: string
  recommendedAction: string
  expectedOutcome: string
  risk: string
  dataLimitations: string
  missingEvidence: string[]
}

// Phase 39 — the action plan attached to the leadership decision card.
export interface ActionPlanSchema {
  nextStep: string
  owner: string
  review: string             // "30-day"
  validationFirst?: boolean
  actions?: {
    title: string; description: string; priority: string; rationale: string
    owner: string; phase: string; linkedEvidence: string[]
  }[]
  successMetrics?: { leading: string[]; lagging: string[]; note?: string }
}

// Phase 37.5 — confidence traceability (37.5.5): the sources the confidence score is derived from.
export interface ConfidenceTraceabilitySchema {
  available: boolean
  note?: string             // "Confidence source unavailable." when not available
  score?: number
  label?: string
  sources?: { source: string; value: number }[]
  reasons?: string[]
}

// Phase 37.5 — decision challenge mode (37.5.7).
export interface DecisionChallengeSchema {
  whyThis: string
  whyNotAlternative: string
  whatWouldChange: string[]
  evidence: string[]
}

export interface DecisionLayerSchema {
  briefing: DecisionBriefingSchema
  drivers: DriverCardSchema[]
  risks: RiskCardSchema[]
  recommendations: RecommendationCardSchema[]
  forecastOutlook: ForecastOutlookSchema | null
  fallback: string | null  // set only when drivers+risks+recommendations are all empty
  emptyMessages: { drivers: string; risks: string; recommendations: string }
  order: string[]
  leadershipDecision?: LeadershipDecisionSchema | null   // Phase 37
}
