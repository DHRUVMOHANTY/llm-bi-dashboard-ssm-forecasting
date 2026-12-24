"""
v1.2 Task 4/8 — Confidence Explainability + Executive Explainability Card.

Found live (v1.2 audit, HR memo): ``decision_intelligence.confidence.decision_confidence()``
already computes a full breakdown — score, label, forecast/entity/risk/opportunity components,
and itemized ``reasons`` — but ``surface_adapter.leadership_decision_card()`` (the ONLY card
every surface actually renders) dropped everything except the raw score and label:

    {"confidence": 42.9, "confidenceLabel": "Low"}   # every reason/component discarded

This module adds no new confidence computation (the score/label stay exactly what Phase 37.7
already decided) — it only exposes what already exists, plus a deterministic "how to improve"
derivation from which component is weakest. No LLM, no new architecture.
"""
from __future__ import annotations

from .models import DecisionConfidence, DecisionPackage

_STRONG, _WEAK = 70.0, 45.0


def _strength_label(score: float) -> str:
    if score >= _STRONG:
        return "Strong"
    if score >= _WEAK:
        return "Moderate"
    return "Weak"


# component key → (display name, improvement suggestion when weak)
_COMPONENTS: tuple[tuple[str, str, str], ...] = (
    ("entity_confidence", "Causal evidence",
     "Add dimensional/entity-level data (department, region, segment, product) so a root cause "
     "can be attributed instead of inferred."),
    ("forecast_confidence", "Forecast evidence",
     "Extend the historical time series — a longer, more regular history sharpens the forecast."),
    ("risk_certainty", "Risk evidence",
     "Add risk-relevant context (thresholds, historical incidents) to sharpen risk detection."),
    ("opportunity_quality", "Opportunity evidence",
     "Add more granular entity/segment data so opportunity scoring has a larger sample."),
    # v2.0 Task 13 — the two factors the audit found completely absent from the score before
    # this phase (ANALYTICS_ENGINE_AUDIT.md's confidence checklist).
    ("driver_reliability", "Driver reliability",
     "Improve the driver engine's own confidence — a longer, cleaner dimension breakdown "
     "sharpens driver attribution."),
    ("traceability", "Business traceability",
     "Author this metric as a KPI in the resolved knowledge pack so the decision traces to a "
     "curated business concept, not just a statistical read."),
)


def confidence_explanation(conf: DecisionConfidence | None) -> dict:
    """v1.2 Task 4 — never display a raw percentage alone. Level + Reasons + Evidence Strength +
    How to Improve, built entirely from fields ``DecisionConfidence`` already computes."""
    if conf is None:
        return {"score": None, "label": "", "reasons": [], "evidenceStrength": [],
                "howToImprove": []}
    strength: list[dict] = []
    improve: list[str] = []
    for attr, display, suggestion in _COMPONENTS:
        val = float(getattr(conf, attr, 0.0) or 0.0)
        lvl = _strength_label(val)
        strength.append({"factor": display, "score": round(val, 1), "level": lvl})
        if lvl == "Weak":
            improve.append(suggestion)
    if not improve:
        improve.append("Evidence is already strong across all components; no specific gap to close.")
    return {
        "score": round(conf.score, 1), "label": conf.label,
        "reasons": list(conf.reasons or []),
        "evidenceStrength": strength,
        "howToImprove": improve,
    }


def explainability_card(pkg: DecisionPackage) -> dict:
    """v1.2 Task 8 — every executive recommendation exposes: what happened, why, evidence,
    confidence (with breakdown), business impact, recommended action, expected outcome, risk,
    data limitations, missing evidence. Assembled entirely from fields the package already
    carries (``surface_adapter.leadership_decision_card`` covers most of these — this adds the
    confidence breakdown and the two fields that were previously implicit or absent)."""
    rec = pkg.recommended_option
    conf_block = confidence_explanation(pkg.decision_confidence)
    missing_evidence: list[str] = []
    if pkg.decision_confidence is not None:
        for factor in conf_block["evidenceStrength"]:
            if factor["level"] == "Weak":
                missing_evidence.append(f"{factor['factor']} is weak ({factor['score']}/100).")
    if not pkg.sufficient:
        missing_evidence.append(pkg.insufficient_reason or "Evidence is insufficient for a high-confidence call.")

    return {
        "whatHappened": pkg.headline,
        "why": (rec.description if rec else "") or (rec.rationale if rec else ""),
        "evidence": [e for e in (pkg.supporting_evidence or []) if (e or "").strip()],
        "confidence": conf_block,
        "businessImpact": (rec.expected_impact if rec else "") or pkg.expected_outcome,
        "recommendedAction": pkg.recommended_action,
        "expectedOutcome": pkg.expected_outcome,
        "risk": rec.expected_downside if rec else "",
        # v1.2 Task 8 — always a stated fact, never a blank field: say plainly when there is
        # nothing to flag rather than omitting the key (an empty field reads as "forgot to
        # check", not "checked, and it's clean").
        "dataLimitations": pkg.insufficient_reason or "No material data limitations identified for this decision.",
        "missingEvidence": missing_evidence,
    }
