"""
Shadow Ranking Validation Sprint — engine.

Answers, experimentally and offline: "if headline selection used the Evidence Coverage Sprint's
richer, wider-candidate evidence today, would the outcome be different — and better?" Nothing
here is called by any production code path. See ``__init__.py``'s import-boundary note.

Two deliberate departures from production ``executive_metric_intelligence``:

1. ``forecast_relevance``/``risk_contribution`` are recomputed from the ``EvidenceCoverage`` side
   channel (up to 25 ranked candidates) instead of the narrow ``bundle.figures``/``bundle.risks``
   (historically 1-4 candidates) — the exact substitution the Evidence Coverage Sprint's own
   closing line anticipated ("a future headline optimization sprint will use this richer
   evidence").
2. Two NEW factors, ``driver_strength`` and ``recommendation_strength`` (8 points each), sourced
   from the same side channel — these did not exist as ranking inputs anywhere before.
3. The BUSINESS-default eligibility gate is widened to also admit OPERATIONAL candidates, gated
   by a materiality margin (mirrors ``_SAME_CLASS_MARGIN``'s existing, already-shipped pattern
   for same-class swaps) — this tests Minimum Fix Recommendation #1 from the Headline Ranking
   Audit, which explicitly said this widening is unsafe WITHOUT richer evidence coverage first;
   this sprint provides that coverage, so the combination is what's under test here.

Every other rule (class order, PROTECTED/NON_PROMOTABLE membership, the STRUCTURAL/TECHNICAL
floor Sprint 2 already shipped, the OPERATIONAL-default rule) is reused UNCHANGED from
``executive_metric_intelligence`` — this experiment isolates evidence richness + the one
targeted eligibility widening, not a wholesale new ranking design.
"""
from __future__ import annotations

from executive_metric_intelligence.classifier import classify_metric
from executive_metric_intelligence.importance import score_business_importance
from executive_metric_intelligence.models import CLASS_ORDER, NON_PROMOTABLE, PROTECTED, MetricClass

from .models import ShadowCandidateScore, ShadowRankingResult

_W_DRIVER_STRENGTH = 8.0
_W_RECOMMENDATION_STRENGTH = 8.0

# Same materiality discipline as executive_metric_intelligence.headline._SAME_CLASS_MARGIN —
# a cross-class (Business -> Operational) swap needs a real score gap, not mere existence, or
# the Headline Ranking Audit's own finding recurs (a heavily-tied Operational pool would pick an
# alphabetically-first candidate, not the best one).
_CROSS_CLASS_MARGIN = 15.0


def _evidence_for(evidence_coverage, name: str):
    if evidence_coverage is None:
        return None
    return evidence_coverage.by_metric.get(name)


def compute_shadow_score(name: str, profile, adapter, bundle, evidence_coverage,
                         decision_package=None) -> ShadowCandidateScore:
    """The production ``score_business_importance`` breakdown, with ``forecast_relevance`` and
    ``risk_contribution`` recomputed from ``evidence_coverage`` (when available — degrades to the
    production value when it isn't, e.g. a candidate beyond the coverage cap), plus two new
    factors."""
    base = score_business_importance(name, profile, adapter, bundle, decision_package)
    components = dict(base.components)
    reasons = list(base.reasons)

    ev = _evidence_for(evidence_coverage, name)
    if ev is not None:
        has_fc = ev.forecast is not None
        components["forecast_relevance"] = (15.0 if has_fc else 0.0)
        reasons = [r for r in reasons if not r.startswith("has a live forecast")
                   and not r.startswith("forecast-eligible") and not r.startswith("not forecast-relevant")]
        reasons.append("has a live forecast (EvidenceCoverage)" if has_fc
                       else "no forecast in EvidenceCoverage (attempted, unavailable, or beyond cap)")

        has_risk = bool(ev.risks)
        components["risk_contribution"] = (12.0 if has_risk else 0.0)
        reasons = [r for r in reasons if not r.endswith("cited by any live risk")
                   and not r.startswith("cited by a live risk")]
        reasons.append(f"{len(ev.risks)} risk(s) in EvidenceCoverage" if has_risk
                       else "no risks in EvidenceCoverage")

        has_driver = bool(ev.drivers)
        components["driver_strength"] = _W_DRIVER_STRENGTH if has_driver else 0.0
        reasons.append(f"{len(ev.drivers)} driver(s) in EvidenceCoverage" if has_driver
                       else "no drivers in EvidenceCoverage (shadow-only factor)")

        has_rec = bool(ev.recommendations)
        components["recommendation_strength"] = _W_RECOMMENDATION_STRENGTH if has_rec else 0.0
        reasons.append(f"{len(ev.recommendations)} recommendation(s) in EvidenceCoverage" if has_rec
                       else "no recommendations in EvidenceCoverage (shadow-only factor)")
    else:
        components.setdefault("driver_strength", 0.0)
        components.setdefault("recommendation_strength", 0.0)
        reasons.append("no EvidenceCoverage entry for this candidate (beyond cap, or coverage unavailable)")

    total = sum(components.values())
    return ShadowCandidateScore(
        name=name, metric_class=MetricClass.OPERATIONAL.value, tier=getattr(profile, "tier", 0),
        statistical_score=getattr(profile, "importance_score", 0.0),
        components=components, reasons=tuple(reasons), score=round(total, 2))


def _shadow_eligible(default_name, default_class, all_profiles, classes) -> tuple[list, str]:
    """Reuses executive_metric_intelligence's own class-eligibility rule for every branch EXCEPT
    BUSINESS-default, which is widened to also admit OPERATIONAL (see module docstring point 3).
    Returns (eligible_profiles, human-readable gate reason) for traceability."""
    if default_class is MetricClass.EXECUTIVE:
        return [], "default already EXECUTIVE — nothing outranks it by class"
    if default_class in PROTECTED:  # BUSINESS
        eligible = [p for p in all_profiles
                    if p.name != default_name
                    and classes[p.name].metric_class in (MetricClass.EXECUTIVE, MetricClass.BUSINESS,
                                                          MetricClass.OPERATIONAL)]
        return eligible, ("SHADOW WIDENING: default is BUSINESS — eligible = {EXECUTIVE, BUSINESS, "
                          "OPERATIONAL} (production restricts this to {EXECUTIVE, BUSINESS} only); "
                          "an OPERATIONAL candidate needs a real score margin to actually win — see gate below")
    if default_class in NON_PROMOTABLE:  # STRUCTURAL/TECHNICAL — same as production (Sprint 2)
        eligible = [p for p in all_profiles
                    if p.name != default_name
                    and classes[p.name].metric_class in (MetricClass.EXECUTIVE, MetricClass.BUSINESS,
                                                          MetricClass.OPERATIONAL)]
        return eligible, "default is STRUCTURAL/TECHNICAL — eligible = {EXECUTIVE, BUSINESS, OPERATIONAL} (same as production)"
    # OPERATIONAL default — same as production
    eligible = [p for p in all_profiles if p.name != default_name and classes[p.name].metric_class in PROTECTED]
    return eligible, "default is OPERATIONAL — eligible = {EXECUTIVE, BUSINESS} (same as production)"


def compute_shadow_ranking(all_profiles, default_name, adapter, bundle, evidence_coverage,
                           decision_package=None) -> ShadowRankingResult:
    """The full shadow ranking for one domain's candidate universe. Never mutates its inputs,
    never persists anything, never touches any production object."""
    if not all_profiles or not default_name:
        return ShadowRankingResult(default_name=default_name, default_class=None, winner=None,
                                   gate_reason="no candidates or no default")

    classes = {p.name: classify_metric(p.name, p, adapter) for p in all_profiles}
    default_classification = classes.get(default_name)
    if default_classification is None:
        return ShadowRankingResult(default_name=default_name, default_class=None, winner=None,
                                   gate_reason="default candidate not found in ranking")
    default_class = default_classification.metric_class

    all_scores = {p.name: compute_shadow_score(p.name, p, adapter, bundle, evidence_coverage,
                                               decision_package)
                 for p in all_profiles}
    for name, cs in all_scores.items():
        all_scores[name] = ShadowCandidateScore(
            name=cs.name, metric_class=classes[name].metric_class.value, tier=cs.tier,
            statistical_score=cs.statistical_score, components=cs.components,
            reasons=cs.reasons, score=cs.score)

    eligible, gate_reason = _shadow_eligible(default_name, default_class, all_profiles, classes)
    if not eligible:
        return ShadowRankingResult(default_name=default_name, default_class=default_class.value,
                                   winner=default_name, all_scores=all_scores, gate_reason=gate_reason)

    ranked = sorted(eligible, key=lambda p: (
        CLASS_ORDER[classes[p.name].metric_class], -all_scores[p.name].score,
        -all_scores[p.name].statistical_score, p.name))
    best = ranked[0]
    best_class = classes[best.name].metric_class

    if best_class is not default_class:
        # Cross-class replacement. For the SHADOW-WIDENED Business->Operational case specifically,
        # require the margin (production's own materiality discipline, extended to this new case);
        # every other cross-class case (Structural/Technical floor, Operational default) is a
        # categorical improvement exactly as production already treats it — no margin needed.
        if default_class in PROTECTED and best_class is MetricClass.OPERATIONAL:
            gap = all_scores[best.name].score - all_scores[default_name].score
            if gap < _CROSS_CLASS_MARGIN:
                return ShadowRankingResult(default_name=default_name, default_class=default_class.value,
                                           winner=default_name, eligible=tuple(p.name for p in eligible),
                                           all_scores=all_scores,
                                           gate_reason=gate_reason + f" | best Operational candidate "
                                           f"'{best.name}' scored only {gap:.2f} above default "
                                           f"(margin required: {_CROSS_CLASS_MARGIN}) — default stands")
        return ShadowRankingResult(default_name=default_name, default_class=default_class.value,
                                   winner=best.name, eligible=tuple(p.name for p in eligible),
                                   all_scores=all_scores, gate_reason=gate_reason)

    # Same class as default (both BUSINESS) — same-class margin, mirroring production exactly.
    gap = all_scores[best.name].score - all_scores[default_name].score
    winner = best.name if gap >= _CROSS_CLASS_MARGIN else default_name
    return ShadowRankingResult(default_name=default_name, default_class=default_class.value,
                               winner=winner, eligible=tuple(p.name for p in eligible),
                               all_scores=all_scores, gate_reason=gate_reason)
