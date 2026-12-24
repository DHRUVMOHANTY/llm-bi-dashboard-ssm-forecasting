"""
Phase 37.5.11 — Traceability score.

Measures how well the decision is backed by linked evidence: of the evidence that EXISTS, how
much is connected to the recommendation/decision. Dimensions that don't apply (no forecast in a
flat business, no risks in a steady one) are excluded from the denominator rather than scored
as failures — traceability is "is what we have traced", not "do we have everything". An
insufficient decision scores low honestly (its recommendation has no evidence).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .models import FORECAST, RECOMMENDATION, RISK


@dataclass
class TraceabilityScore:
    overall: int                          # 0–100
    recommendation_coverage: float        # 0–1
    forecast_coverage: float | None       # None = not applicable (no forecast to trace)
    risk_coverage: float | None
    decision_coverage: float
    evidence_completeness: float
    components: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "overall": self.overall,
            "recommendationCoverage": round(self.recommendation_coverage, 2),
            "forecastCoverage": (round(self.forecast_coverage, 2)
                                 if self.forecast_coverage is not None else None),
            "riskCoverage": (round(self.risk_coverage, 2)
                             if self.risk_coverage is not None else None),
            "decisionCoverage": round(self.decision_coverage, 2),
            "evidenceCompleteness": round(self.evidence_completeness, 2),
            "components": self.components,
        }


# weight per dimension (applicable dimensions are renormalised)
_WEIGHTS = {"recommendation": 0.30, "evidence": 0.25, "decision": 0.20,
            "forecast": 0.15, "risk": 0.10}


def score_traceability(graph, pkg=None) -> TraceabilityScore:
    rec = graph.recommendation_node()

    if rec is None or not getattr(graph, "sufficient", True):
        # No recommendation lineage to trace → honestly low.
        return TraceabilityScore(overall=0, recommendation_coverage=0.0,
                                 forecast_coverage=None, risk_coverage=None,
                                 decision_coverage=0.0, evidence_completeness=0.0,
                                 components={"note": "insufficient evidence"})

    support = graph.supporting_nodes(rec.id)
    n_support = len([n for n in support if n.type not in ("confidence", "confidence_source")])

    rec_cov = 1.0 if n_support >= 1 else 0.0
    evidence_completeness = min(1.0, n_support / 3.0)          # 3+ linked signals = complete

    # decision coverage: recommendation derived_from decision AND confidence linked.
    has_derived = any(e.relationship == "derived_from" and e.source == rec.id
                      for e in graph.edges)
    has_conf = bool(graph.nodes_of("confidence"))
    decision_cov = (0.5 if has_derived else 0.0) + (0.5 if has_conf else 0.0)

    # forecast / risk — applicable only if such a node exists at all.
    fc_nodes = graph.nodes_of(FORECAST)
    forecast_cov = (1.0 if any(_links_to(graph, n.id, rec.id) for n in fc_nodes)
                    else 0.0) if fc_nodes else None
    risk_nodes = graph.nodes_of(RISK)
    risk_cov = (1.0 if any(_links_to(graph, n.id, rec.id) for n in risk_nodes)
                else 0.0) if risk_nodes else None

    vals = {"recommendation": rec_cov, "evidence": evidence_completeness,
            "decision": decision_cov}
    if forecast_cov is not None:
        vals["forecast"] = forecast_cov
    if risk_cov is not None:
        vals["risk"] = risk_cov

    wsum = sum(_WEIGHTS[k] for k in vals)
    overall = round(sum(_WEIGHTS[k] * v for k, v in vals.items()) / wsum * 100) if wsum else 0

    return TraceabilityScore(
        overall=overall, recommendation_coverage=rec_cov, forecast_coverage=forecast_cov,
        risk_coverage=risk_cov, decision_coverage=decision_cov,
        evidence_completeness=evidence_completeness,
        components={k: round(v, 2) for k, v in vals.items()})


def _links_to(graph, source_id: str, target_id: str) -> bool:
    return any(e.source == source_id and e.target == target_id for e in graph.edges)
