"""
Phase 37 — Decision Intelligence · models.

The platform already explains what happened (drivers/entity intelligence), why it matters
(risks/narrative authority) and what could happen next (forecasts). It does NOT yet answer
the only question a leadership team actually asks: *what should we do, and what happens if we
do nothing?*

These structures are a REASONING layer, never a new analytics engine. Every field is derived
from intelligence the package already computed — the canonical decision (Phase 36 Narrative
Authority), the evidence-backed recommendations (Phase 29B.3), the entity opportunities
(Phase 35), the forecasts, and the risks. Decision Intelligence ranks, scores, costs and
elaborates that material; it computes no new numbers of its own.

Honesty is structural: a flat business with no opportunities is allowed to resolve to
"Insufficient evidence for a high-confidence recommendation." `DecisionPackage.sufficient`
carries that verdict so no surface fabricates urgency, confidence, or an action.
"""
from __future__ import annotations

from dataclasses import dataclass, field


# ── 37.2 — decision score (six dimensions, 0–10) ────────────────────────────────────

@dataclass
class DecisionScore:
    """A recommendation scored on six dimensions so the platform can RANK decisions.

    All dimensions are favourability-oriented on a 0–10 scale — higher is always "more
    attractive to act on now". Two fields are deliberately inverted from their plain-English
    name so the positive weights stay coherent:

      reversibility        10 = fully reversible (safe to try); low = hard to walk back.
      execution_difficulty 10 = LOW difficulty / easy to execute; low = operationally hard.

    overall = 0.30·impact + 0.20·confidence + 0.15·urgency + 0.10·reversibility
            + 0.10·execution_difficulty + 0.15·strategic_alignment
    """
    impact: float                 # magnitude of the expected effect
    confidence: float             # how strongly the evidence supports the action
    urgency: float                # how time-sensitive acting is
    reversibility: float          # 10 = fully reversible
    execution_difficulty: float   # 10 = easy to execute (see note above)
    strategic_alignment: float    # alignment with the lead strategic metric
    overall_score: float = 0.0

    _WEIGHTS = (("impact", 0.30), ("confidence", 0.20), ("urgency", 0.15),
                ("reversibility", 0.10), ("execution_difficulty", 0.10),
                ("strategic_alignment", 0.15))

    @classmethod
    def compute(cls, *, impact, confidence, urgency, reversibility,
                execution_difficulty, strategic_alignment) -> "DecisionScore":
        vals = {"impact": impact, "confidence": confidence, "urgency": urgency,
                "reversibility": reversibility, "execution_difficulty": execution_difficulty,
                "strategic_alignment": strategic_alignment}
        vals = {k: round(_clamp10(v), 2) for k, v in vals.items()}
        overall = round(sum(vals[k] * w for k, w in cls._WEIGHTS), 2)
        return cls(overall_score=overall, **vals)

    def to_dict(self) -> dict:
        return {
            "impact": self.impact, "confidence": self.confidence, "urgency": self.urgency,
            "reversibility": self.reversibility,
            "executionDifficulty": self.execution_difficulty,
            "strategicAlignment": self.strategic_alignment,
            "overall": self.overall_score,
        }


# ── 37.3 — a single strategic option ────────────────────────────────────────────────

@dataclass
class DecisionOption:
    title: str
    description: str = ""
    expected_impact: str = ""
    expected_downside: str = ""
    confidence: float = 0.0          # 0–1
    urgency: str = "moderate"        # low | moderate | high | critical
    supporting_evidence: list[str] = field(default_factory=list)
    score: float = 0.0               # the DecisionScore.overall (0–10)
    rationale: str = ""

    def to_dict(self) -> dict:
        return {
            "title": self.title, "description": self.description,
            "expectedImpact": self.expected_impact, "expectedDownside": self.expected_downside,
            "confidence": round(self.confidence, 2), "urgency": self.urgency,
            "supportingEvidence": self.supporting_evidence,
            "score": round(self.score, 2), "rationale": self.rationale,
        }


# ── 37.4 — ranked opportunity ───────────────────────────────────────────────────────

@dataclass
class OpportunityRank:
    entity: str
    dimension: str
    opportunity_score: float         # 0–10 composite
    growth_score: float
    size_score: float
    durability_score: float
    risk_score: float                # higher = MORE concentration/fragility risk
    confidence: float                # 0–1
    ranking: int = 0
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "entity": self.entity, "dimension": self.dimension,
            "opportunityScore": round(self.opportunity_score, 2),
            "growthScore": round(self.growth_score, 2),
            "sizeScore": round(self.size_score, 2),
            "durabilityScore": round(self.durability_score, 2),
            "riskScore": round(self.risk_score, 2),
            "confidence": round(self.confidence, 2),
            "ranking": self.ranking, "reason": self.reason,
        }


# ── 37.5 — cost of inaction ─────────────────────────────────────────────────────────

@dataclass
class InactionRisk:
    metric: str
    expected_erosion: str            # what is lost / what stalls if nothing is done
    forecast_support: str            # the forecast clause that grounds it (may be "")
    risk_support: str                # the risk that grounds it (may be "")
    severity: str                    # low | moderate | high | critical
    summary: str                     # one executive sentence

    def to_dict(self) -> dict:
        return {
            "metric": self.metric, "expectedErosion": self.expected_erosion,
            "forecastSupport": self.forecast_support, "riskSupport": self.risk_support,
            "severity": self.severity, "summary": self.summary,
        }


# ── 37.7 — decision confidence (0–100) ──────────────────────────────────────────────

@dataclass
class DecisionConfidence:
    score: float                     # 0–100
    label: str                       # Low | Moderate | High
    forecast_confidence: float       # 0–100 component
    entity_confidence: float
    risk_certainty: float
    opportunity_quality: float
    # v2.0 Task 13 — two factors the audit found completely absent from the score before this
    # phase (ANALYTICS_ENGINE_AUDIT.md's confidence-engine checklist): the driver engine's own
    # confidence on the metric's actual drivers, and whether the metric traces to an authored EKL
    # KPI at all. Neutral defaults (50.0) when unavailable — never fabricated precision.
    driver_reliability: float = 50.0
    traceability: float = 50.0
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "score": round(self.score, 1), "label": self.label,
            "forecastConfidence": round(self.forecast_confidence, 1),
            "entityConfidence": round(self.entity_confidence, 1),
            "riskCertainty": round(self.risk_certainty, 1),
            "opportunityQuality": round(self.opportunity_quality, 1),
            "driverReliability": round(self.driver_reliability, 1),
            "traceability": round(self.traceability, 1),
            "reasons": self.reasons,
        }


# ── 37.6 — the decision package ─────────────────────────────────────────────────────

@dataclass
class DecisionPackage:
    """The single answer to 'what should leadership do next, why, and what if they don't?'"""
    metric: str
    sufficient: bool                 # False → honest "insufficient evidence" (37.11/37.12)
    recommended_action: str
    alternative_action: str
    cost_of_inaction: InactionRisk
    decision_confidence: DecisionConfidence
    decision_score: DecisionScore
    expected_outcome: str
    supporting_evidence: list[str] = field(default_factory=list)
    recommended_option: DecisionOption | None = None
    alternative_option: DecisionOption | None = None
    opportunities: list[OpportunityRank] = field(default_factory=list)
    archetype: str = ""
    headline: str = ""
    insufficient_reason: str = ""
    # 54D: OPTIONAL, additive business-context traceability sourced ONLY from the Narrative Adapter
    # (Phase 54B). None on the default/disabled path — and then OMITTED from to_dict(), so the
    # decision package and every stamped surface remain byte-identical. It never influences the
    # recommended action, alternative, ranking, scoring, confidence or wording; it is read-only
    # lineage (pack, concept, KPI, rule, reasoning, decision, confidence) only.
    business_context: dict | None = None
    # 55C: OPTIONAL, additive decision enrichment sourced from the Narrative Adapter (Phase 54B).
    # Scoped to the primary metric's authored KPI. None on the default/disabled path — OMITTED from
    # to_dict() → byte-identical. It never influences the recommended action, alternative, ranking,
    # scoring, confidence, or evidence ordering.
    decision_enrichment: dict | None = None

    def to_dict(self) -> dict:
        out = {
            "metric": self.metric,
            "sufficient": self.sufficient,
            "recommendedAction": self.recommended_action,
            "alternativeAction": self.alternative_action,
            "costOfInaction": self.cost_of_inaction.to_dict() if self.cost_of_inaction else None,
            "decisionConfidence": self.decision_confidence.to_dict() if self.decision_confidence else None,
            "decisionScore": self.decision_score.to_dict() if self.decision_score else None,
            "expectedOutcome": self.expected_outcome,
            "supportingEvidence": self.supporting_evidence,
            "recommendedOption": self.recommended_option.to_dict() if self.recommended_option else None,
            "alternativeOption": self.alternative_option.to_dict() if self.alternative_option else None,
            "opportunities": [o.to_dict() for o in self.opportunities],
            "archetype": self.archetype,
            "headline": self.headline,
            "insufficientReason": self.insufficient_reason,
        }
        # Additive only when the adapter supplied context (feature-flag ON). Absent by default →
        # byte-identical output.
        if self.business_context is not None:
            out["businessContext"] = self.business_context
        if self.decision_enrichment is not None:
            out["decisionEnrichment"] = self.decision_enrichment
        return out

    def card(self) -> dict:
        """The compact Leadership Decision card (37.9) — recommended action, confidence,
        impact, urgency — plus the cost-of-inaction one-liner."""
        impact_label = _impact_label(self.decision_score.impact if self.decision_score else 0.0)
        return {
            "recommendedAction": self.recommended_action,
            "confidence": round(self.decision_confidence.score, 1) if self.decision_confidence else None,
            "confidenceLabel": self.decision_confidence.label if self.decision_confidence else "",
            "impact": impact_label,
            "urgency": self.recommended_option.urgency if self.recommended_option else "moderate",
            "costOfInaction": self.cost_of_inaction.summary if self.cost_of_inaction else "",
            "sufficient": self.sufficient,
        }


# ── small shared helpers ────────────────────────────────────────────────────────────

def _clamp10(v) -> float:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(10.0, v))


def _impact_label(score10: float) -> str:
    if score10 >= 7.0:
        return "High"
    if score10 >= 4.5:
        return "Moderate"
    return "Low"
