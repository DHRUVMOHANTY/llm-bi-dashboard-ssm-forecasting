"""
Ruleset 3 — Business Importance Score (Phase 67A; evidence-bundle factors added by the
Production Integration sprint that followed Shadow Ranking Validation).

Combines named factors into one score with itemized reasons — never a bare percentage (the same
"explain why" discipline as Phase 66B's confidence derivation, Ruleset 7 of that phase).
Statistical significance is deliberately the smallest-weighted factor, per the brief's explicit
"do not rank using statistical score alone."

Base seven factors sum to 100:

    EKL priority              25   authored ``concept.importance`` (or a neutral 0.5 prior when
                                    the metric is an authored KPI whose concept didn't resolve)
    Business criticality      15   authored ``business_impact`` / ``executive_decision`` text exists
    Decision impact           15   the live decision package concerns this exact metric (only
                                    evaluable once Decision Intelligence has run — see below)
    Forecast relevance        15   a live forecast exists for this metric (half credit if merely
                                    forecast-eligible per metric_intelligence) — sourced from
                                    ``evidence_coverage`` when available (see below), else from the
                                    narrow ``bundle.figures``
    Risk contribution         12   a live risk cites this metric — sourced from ``evidence_coverage``
                                    when available, else from the narrow ``bundle.risks``
    Cross-domain importance   10   the concept's role is a domain-neutral value driver (revenue,
                                    profit, margin, retention), or a core-entity count
    Statistical significance   8   metric_intelligence's own importance_score, normalised

Two additional factors, validated offline by the Shadow Ranking Validation sprint
(``shadow_ranking/engine.py``), are added ONLY when an ``evidence_coverage`` (Evidence Coverage
Sprint's wide, ~25-candidate side channel) is supplied and has an entry for this candidate —
absent that, they contribute 0 and the total stays 100, byte-identical to pre-integration
behavior:

    Driver strength             8   a live driver (driver_engine) explains this metric, per
                                    ``evidence_coverage``
    Recommendation strength     8   a live recommendation (recommendation_engine) cites this
                                    metric, per ``evidence_coverage``

These weights are the exact, unrecalibrated values the Shadow Ranking Validation sprint measured
(``SHADOW_SCORE_ANALYSIS.md``) — deliberately not renormalized against the base 100, matching what
was actually tested before promotion to production.

Ordering constraint: headline SELECTION happens before Decision Intelligence runs (Phase 59A's
pipeline order — see ``studio_session/orchestrator.py::_build_canonical_analysis``), so scoring a
candidate mid-selection can never know whether it will become the metric a decision package is
built for. Decision impact honestly contributes 0 with a "not yet computable" reason at that point
— never fabricated — and is only ever a real signal when this function is called post-hoc (e.g.
``qa_engine``'s ``check_business_importance``, called after the decision package exists).
"""

from __future__ import annotations

from .classifier import _authored_concept, _is_vanity_profile
from .models import ImportanceBreakdown

_W_EKL_PRIORITY = 25.0
_W_BUSINESS_CRITICALITY = 15.0
_W_DECISION_IMPACT = 15.0
_W_FORECAST_RELEVANCE = 15.0
_W_RISK_CONTRIBUTION = 12.0
_W_CROSS_DOMAIN = 10.0
_W_STATISTICAL = 8.0
_W_DRIVER_STRENGTH = 8.0
_W_RECOMMENDATION_STRENGTH = 8.0

_CROSS_DOMAIN_ROLES = ("revenue", "profit", "margin", "retention")


def _metric_in_risks(name: str, bundle) -> bool:
    risks = getattr(bundle, "risks", None) or ()
    return any(getattr(r, "metric", None) == name for r in risks)


def _decision_impact(name: str, decision_package) -> bool | None:
    """``None`` — not yet computable (no decision package built yet, or it concerns a different
    metric than ``name``, in which case this candidate simply isn't evaluable for this factor).
    ``True``/``False`` — the live decision package concerns exactly this metric, sufficient or not."""
    if decision_package is None:
        return None
    if getattr(decision_package, "metric", None) != name:
        return None
    return bool(getattr(decision_package, "sufficient", False))


def _has_forecast(name: str, bundle) -> bool:
    figures = getattr(bundle, "figures", None)
    fig = figures.get(name) if figures is not None else None
    return fig is not None and getattr(fig, "forecast_growth", None) is not None


def score_business_importance(name: str, profile=None, adapter=None, bundle=None,
                               decision_package=None, evidence_coverage=None) -> ImportanceBreakdown:
    components: dict[str, float] = {}
    reasons: list[str] = []

    ev = evidence_coverage.by_metric.get(name) if evidence_coverage is not None else None

    kpi, concept = _authored_concept(name, adapter)
    ekl_priority = concept.importance if concept is not None else (0.5 if kpi is not None else 0.0)
    components["ekl_priority"] = ekl_priority * _W_EKL_PRIORITY
    if concept is not None:
        reasons.append(f"EKL priority {ekl_priority:.2f} (authored concept.importance)")
    elif kpi is not None:
        reasons.append(f"EKL priority {ekl_priority:.2f} (authored KPI, neutral concept prior)")
    else:
        reasons.append("EKL priority 0.00 (unauthored)")

    criticality = 0.0
    if adapter is not None and getattr(adapter, "is_available", False) and kpi is not None:
        reasoning = next((r for r in adapter.executive_reasoning() if r.kpi_id == kpi.id), None)
        if reasoning is not None and (reasoning.business_impact or reasoning.executive_decision):
            criticality = 1.0
    components["business_criticality"] = criticality * _W_BUSINESS_CRITICALITY
    reasons.append("authored business impact / executive decision present" if criticality
                   else "no authored business criticality text")

    impact = _decision_impact(name, decision_package)
    if impact is None:
        components["decision_impact"] = 0.0
        reasons.append("decision impact not yet computable (scored before Decision Intelligence, "
                        "or this candidate isn't the live decision's metric)")
    else:
        components["decision_impact"] = (1.0 if impact else 0.0) * _W_DECISION_IMPACT
        reasons.append("drives a sufficient live decision" if impact
                       else "drives a decision with insufficient evidence")

    if ev is not None:
        has_fc = ev.forecast is not None
        components["forecast_relevance"] = _W_FORECAST_RELEVANCE if has_fc else 0.0
        reasons.append("has a live forecast (EvidenceCoverage)" if has_fc
                       else "no forecast in EvidenceCoverage (attempted, unavailable, or beyond cap)")
    else:
        has_fc = _has_forecast(name, bundle)
        forecast_target = bool(getattr(profile, "forecast_target", False)) if profile is not None else False
        fc_score = 1.0 if has_fc else (0.5 if forecast_target else 0.0)
        components["forecast_relevance"] = fc_score * _W_FORECAST_RELEVANCE
        reasons.append("has a live forecast" if has_fc else
                       ("forecast-eligible, not yet forecasted" if forecast_target
                        else "not forecast-relevant"))

    if ev is not None:
        has_risk = bool(ev.risks)
        components["risk_contribution"] = _W_RISK_CONTRIBUTION if has_risk else 0.0
        reasons.append(f"{len(ev.risks)} risk(s) in EvidenceCoverage" if has_risk
                       else "no risks in EvidenceCoverage")
    else:
        in_risk = _metric_in_risks(name, bundle)
        components["risk_contribution"] = (1.0 if in_risk else 0.0) * _W_RISK_CONTRIBUTION
        reasons.append("cited by a live risk" if in_risk else "not cited by any live risk")

    cross_domain = 0.0
    if concept is not None and concept.concept_role in _CROSS_DOMAIN_ROLES:
        cross_domain = 1.0
    elif profile is not None and str(getattr(profile, "role", "")).endswith("COUNT") \
            and not _is_vanity_profile(profile):
        cross_domain = 0.5
    components["cross_domain_importance"] = cross_domain * _W_CROSS_DOMAIN
    reasons.append(f"cross-domain KPI-family signal {cross_domain:.1f}")

    raw_stat = getattr(profile, "importance_score", 0.0) if profile is not None else 0.0
    stat = min(max(raw_stat / 100.0, 0.0), 1.0)
    components["statistical_significance"] = stat * _W_STATISTICAL
    reasons.append(f"statistical importance {stat:.2f} (smallest-weighted factor by design — "
                    f"Ruleset 3: never rank by statistical score alone)")

    has_driver = bool(ev.drivers) if ev is not None else False
    components["driver_strength"] = _W_DRIVER_STRENGTH if has_driver else 0.0
    reasons.append(f"{len(ev.drivers)} driver(s) in EvidenceCoverage" if has_driver
                    else "no drivers in EvidenceCoverage" if ev is not None
                    else "no EvidenceCoverage supplied (driver_strength not evaluable)")

    has_rec = bool(ev.recommendations) if ev is not None else False
    components["recommendation_strength"] = _W_RECOMMENDATION_STRENGTH if has_rec else 0.0
    reasons.append(f"{len(ev.recommendations)} recommendation(s) in EvidenceCoverage" if has_rec
                    else "no recommendations in EvidenceCoverage" if ev is not None
                    else "no EvidenceCoverage supplied (recommendation_strength not evaluable)")

    total = sum(components.values())
    return ImportanceBreakdown(name=name, score=round(total, 2), components=components,
                                reasons=tuple(reasons))
