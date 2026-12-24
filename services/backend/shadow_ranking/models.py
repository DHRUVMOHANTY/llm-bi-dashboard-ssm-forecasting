"""
Shadow Ranking Validation Sprint — contracts.

Plain dataclasses only — no computation lives here (mirrors ``executive_metric_intelligence.
models`` / ``evidence_coverage.models``).
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ShadowCandidateScore:
    """One candidate's shadow score — the SAME 7 factors ``score_business_importance`` already
    computes (identical weights, identical semantics), PLUS 2 new factors this sprint's richer
    EvidenceCoverage makes possible for the first time: driver_strength, recommendation_strength.

    ``ekl_priority``/``business_criticality``/``decision_impact``/``cross_domain_importance``/
    ``statistical_significance`` are carried over UNCHANGED from the real, already-computed
    production ``ImportanceBreakdown`` (they are not sourced from EvidenceCoverage and this
    sprint does not recompute them). ``forecast_relevance`` and ``risk_contribution`` are
    RECOMPUTED from the broader EvidenceCoverage side-channel instead of the narrow
    ``bundle.figures``/``bundle.risks`` production reads — this is the one deliberate
    substitution this experiment is testing.
    """
    name: str
    metric_class: str
    tier: int
    statistical_score: float
    components: dict = field(default_factory=dict)   # 9 named components, already weighted
    reasons: tuple = ()
    score: float = 0.0                                 # sum(components.values())

    def to_dict(self) -> dict:
        return {
            "name": self.name, "metricClass": self.metric_class, "tier": self.tier,
            "statisticalScore": self.statistical_score,
            "components": {k: round(v, 2) for k, v in self.components.items()},
            "reasons": list(self.reasons), "score": round(self.score, 2),
        }


@dataclass(frozen=True)
class ShadowRankingResult:
    """The full Shadow Ranking outcome for one domain — never persisted, never wired into any
    production surface. ``winner`` is the shadow pick; ``eligible`` is the candidate pool the
    shadow eligibility gate allowed through; ``all_scores`` covers every ranked candidate
    (eligible or not) for full traceability."""
    default_name: str | None
    default_class: str | None
    winner: str | None
    eligible: tuple = ()
    all_scores: dict = field(default_factory=dict)   # name -> ShadowCandidateScore
    gate_reason: str = ""

    def to_dict(self) -> dict:
        return {
            "defaultName": self.default_name, "defaultClass": self.default_class,
            "winner": self.winner, "eligible": list(self.eligible),
            "gateReason": self.gate_reason,
            "allScores": {k: v.to_dict() for k, v in self.all_scores.items()},
        }
