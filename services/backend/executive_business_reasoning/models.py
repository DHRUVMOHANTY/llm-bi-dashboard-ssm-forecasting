"""
Phase 69 — Executive Business Reasoning Engine (EBRE): data contracts.

Plain, serialisable dataclasses, matching the style of ``business_plausibility.models`` and
``decision_intelligence.models``. Nothing in this file computes; every module in this package
inspects already-authored (Knowledge Pack) or already-computed (bundle, drivers, risks,
recommendations, decision package) objects and reports through these types. No LLM, no scoring
model beyond named, deterministic weighted sums — every field traces to an authored fact or an
observed figure.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# Priority tiers (Module 2) — a vocabulary over the SAME authored importance score
# metric_intelligence/executive_metric_intelligence already consult; not a second ranking system.
TIER_PRIMARY = "primary"
TIER_SECONDARY = "secondary"
TIER_SUPPORTING = "supporting"
TIER_DIAGNOSTIC = "diagnostic"

# Strategic pattern shapes (Module 5).
PATTERN_ACCELERATION = "acceleration"
PATTERN_DECELERATION = "deceleration"
PATTERN_PLATEAU = "plateau"
PATTERN_RECOVERY = "recovery"
PATTERN_EXPANSION = "expansion"
PATTERN_CONTRACTION = "contraction"
PATTERN_EFFICIENCY_GAIN = "efficiency_gain"
PATTERN_EFFICIENCY_LOSS = "efficiency_loss"
PATTERN_STRUCTURAL_SHIFT = "structural_shift"
PATTERN_VOLATILITY = "volatility"


@dataclass(frozen=True)
class ExecutiveObjective:
    """A business objective a domain's KPIs serve — the reasoning anchor Module 1 supplies.
    ``source`` is "authored" when a pack literally names it (narratives.json
    ``executive_objectives``), "derived" when built from concept_role/polarity/importance
    grouping (every domain, including ones with no explicit authoring yet)."""
    id: str
    name: str
    primary_kpis: tuple[str, ...] = ()          # concept_ids
    source: str = "derived"

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "primaryKpis": list(self.primary_kpis),
                "source": self.source}


@dataclass(frozen=True)
class KPIPriority:
    """One KPI's place in the Primary/Secondary/Supporting/Diagnostic hierarchy (Module 2) —
    derived from the SAME authored ``importance`` score every other engine already reads, never a
    parallel scale."""
    concept_id: str
    name: str
    tier: str
    importance: float

    def to_dict(self) -> dict:
        return {"conceptId": self.concept_id, "name": self.name, "tier": self.tier,
                "importance": round(self.importance, 2)}


@dataclass(frozen=True)
class CausalGraph:
    """The Business Causal Graph (Module 4) — parents/children over the pack's authored
    ``kpi_dependency_graph``, with the reverse (children) edge set computed once, deterministically."""
    parents: dict[str, tuple[str, ...]] = field(default_factory=dict)
    children: dict[str, tuple[str, ...]] = field(default_factory=dict)

    def parents_of(self, concept_id: str) -> tuple[str, ...]:
        return self.parents.get(concept_id, ())

    def children_of(self, concept_id: str) -> tuple[str, ...]:
        return self.children.get(concept_id, ())

    def to_dict(self) -> dict:
        return {"parents": {k: list(v) for k, v in self.parents.items()},
                "children": {k: list(v) for k, v in self.children.items()}}


@dataclass(frozen=True)
class CrossKPIPattern:
    """One cross-KPI reading (Module 3) — a combination of two+ causally-related KPIs' observed
    directions, matched against a domain-general (polarity/role driven, not metric-named)
    archetype. ``confidence`` reflects how many of the pattern's KPIs actually had an observed
    move (partial evidence lowers confidence, never a fabricated full match)."""
    label: str
    narrative: str
    kpis: tuple[str, ...]
    confidence: float

    def to_dict(self) -> dict:
        return {"label": self.label, "narrative": self.narrative, "kpis": list(self.kpis),
                "confidence": round(self.confidence, 2)}


@dataclass(frozen=True)
class StrategicPattern:
    """One KPI's trend SHAPE (Module 5), classified from its own historical series — never a bare
    "increased"/"decreased"."""
    metric: str
    shape: str
    evidence: str

    def to_dict(self) -> dict:
        return {"metric": self.metric, "shape": self.shape, "evidence": self.evidence}


@dataclass(frozen=True)
class DriverExplanation:
    """Driver -> Mechanism -> Evidence -> Magnitude -> Confidence (Module 6) — wraps an existing
    ``driver_engine.Driver`` with a business mechanism clause and, where the causal graph has
    coverage, the parent KPIs' own observed evidence. Never invents a mechanism the graph doesn't
    support: ``mechanism`` is "" when the driver's metric has no authored causal-graph parents."""
    metric: str
    dimension_value: str | None
    direction: str
    contribution_pct: float | None
    mechanism: str
    evidence: tuple[str, ...]
    confidence: float
    explanation: str = ""

    def to_dict(self) -> dict:
        return {"metric": self.metric, "dimensionValue": self.dimension_value,
                "direction": self.direction,
                "contributionPct": (round(self.contribution_pct, 1)
                                     if self.contribution_pct is not None else None),
                "mechanism": self.mechanism, "evidence": list(self.evidence),
                "confidence": round(self.confidence, 2), "explanation": self.explanation}


@dataclass(frozen=True)
class Opportunity:
    """A ranked candidate for leadership attention (Module 7) — built from an existing Risk or
    Recommendation-v2, never a new fabricated concern. ``score`` blends Business Impact (authored
    importance), ROI proxy (impact/effort), Strategic Importance (priority tier) and Confidence."""
    title: str
    source_type: str        # "risk" | "recommendation"
    metric: str | None
    business_impact: float
    roi_proxy: float
    strategic_importance: float
    confidence: float
    score: float
    rationale: str

    def to_dict(self) -> dict:
        return {"title": self.title, "sourceType": self.source_type, "metric": self.metric,
                "businessImpact": round(self.business_impact, 2),
                "roiProxy": round(self.roi_proxy, 2),
                "strategicImportance": round(self.strategic_importance, 2),
                "confidence": round(self.confidence, 2), "score": round(self.score, 2),
                "rationale": self.rationale}


@dataclass(frozen=True)
class EBRERecommendation:
    """Problem -> Root Cause -> Business Lever -> Action -> Expected Outcome (Module 8) — an
    enrichment of an existing forecast-aware ``Recommendation`` (Phase 29B.3), not a second,
    independent recommendation generator."""
    problem: str
    root_cause: str
    business_lever: str
    action: str
    expected_outcome: str
    metric: str | None
    confidence: float
    validation_metric: str = ""

    def to_dict(self) -> dict:
        return {"problem": self.problem, "rootCause": self.root_cause,
                "businessLever": self.business_lever, "action": self.action,
                "expectedOutcome": self.expected_outcome, "metric": self.metric,
                "confidence": round(self.confidence, 2), "validationMetric": self.validation_metric}


@dataclass(frozen=True)
class Contradiction:
    """One rejected business-logic contradiction (Module 9) — detection only, matching this
    project's established "report, not silently rewrite" precedent for narrative-quality issues."""
    kind: str
    message: str
    subjects: tuple[str, ...]
    severity: str = "medium"

    def to_dict(self) -> dict:
        return {"kind": self.kind, "message": self.message, "subjects": list(self.subjects),
                "severity": self.severity}


@dataclass(frozen=True)
class ExecutiveStory:
    """The six-part executive story (Module 10) — assembled from already-computed material
    (findings, drivers, risks, decision package, outcome model); no new reasoning generated here."""
    what_changed: str = ""
    why: str = ""
    why_it_matters: str = ""
    if_nothing_changes: str = ""
    leadership_action: str = ""
    expected_outcome: str = ""

    def to_dict(self) -> dict:
        return {"whatChanged": self.what_changed, "why": self.why,
                "whyItMatters": self.why_it_matters, "ifNothingChanges": self.if_nothing_changes,
                "leadershipAction": self.leadership_action,
                "expectedOutcome": self.expected_outcome}


@dataclass(frozen=True)
class InsightScore:
    """Deterministic quality score for one insight (Module 11) — 8 named dimensions, 0-1 each,
    averaged into ``total``. ``discarded`` when ``total`` falls below the quality floor."""
    subject: str
    cross_kpi_reasoning: float
    business_causality: float
    evidence_quality: float
    actionability: float
    strategic_value: float
    domain_specificity: float
    novelty: float
    non_repetition: float
    total: float
    discarded: bool

    def to_dict(self) -> dict:
        return {"subject": self.subject, "crossKpiReasoning": round(self.cross_kpi_reasoning, 2),
                "businessCausality": round(self.business_causality, 2),
                "evidenceQuality": round(self.evidence_quality, 2),
                "actionability": round(self.actionability, 2),
                "strategicValue": round(self.strategic_value, 2),
                "domainSpecificity": round(self.domain_specificity, 2),
                "novelty": round(self.novelty, 2), "nonRepetition": round(self.non_repetition, 2),
                "total": round(self.total, 2), "discarded": self.discarded}


@dataclass
class ReasoningBundle:
    """The full EBRE output for one canonical analysis — additive, attached to
    ``CanonicalExecutiveAnalysis.reasoning``; never replaces or mutates the objects it reasons over."""
    metric: str = ""
    domain: str = ""
    objectives: list[ExecutiveObjective] = field(default_factory=list)
    primary_objective: ExecutiveObjective | None = None
    priorities: list[KPIPriority] = field(default_factory=list)
    headline_tier: str | None = None
    causal_graph: CausalGraph = field(default_factory=CausalGraph)
    cross_kpi_patterns: list[CrossKPIPattern] = field(default_factory=list)
    strategic_patterns: list[StrategicPattern] = field(default_factory=list)
    driver_explanations: list[DriverExplanation] = field(default_factory=list)
    opportunities: list[Opportunity] = field(default_factory=list)
    recommendations: list[EBRERecommendation] = field(default_factory=list)
    contradictions: list[Contradiction] = field(default_factory=list)
    story: ExecutiveStory = field(default_factory=ExecutiveStory)
    insight_scores: list[InsightScore] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)   # honest "n/a" / skipped-reason trail

    def priority_for(self, concept_id: str) -> KPIPriority | None:
        return next((p for p in self.priorities if p.concept_id == concept_id), None)

    def to_dict(self) -> dict:
        return {
            "metric": self.metric, "domain": self.domain,
            "objectives": [o.to_dict() for o in self.objectives],
            "primaryObjective": self.primary_objective.to_dict() if self.primary_objective else None,
            "priorities": [p.to_dict() for p in self.priorities],
            "headlineTier": self.headline_tier,
            "causalGraph": self.causal_graph.to_dict(),
            "crossKpiPatterns": [p.to_dict() for p in self.cross_kpi_patterns],
            "strategicPatterns": [p.to_dict() for p in self.strategic_patterns],
            "driverExplanations": [d.to_dict() for d in self.driver_explanations],
            "opportunities": [o.to_dict() for o in self.opportunities],
            "recommendations": [r.to_dict() for r in self.recommendations],
            "contradictions": [c.to_dict() for c in self.contradictions],
            "story": self.story.to_dict(),
            "insightScores": [s.to_dict() for s in self.insight_scores],
            "notes": list(self.notes),
        }
