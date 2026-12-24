"""
Ruleset 1 + 5 — Executive Metric Hierarchy headline gate (Phase 67A).

RC1's D-02 fix (``studio_session/orchestrator.py::_ekl_preferred_headline``) already prefers an
authored-KPI candidate over a purely statistical winner, but only among candidates within a small
tie margin of the top score. That leaves the gap Phase 66B's own validation found: on 6 of 11
domains, "Record Count" won the headline OUTRIGHT (not in any tie) because metric_intelligence
keeps a fact-grain Record Count a legitimate tier-2 activity count with no penalty, and no tier-1
statistical metric existed to out-rank it. Ruleset 1 asks for a stronger, non-tie-conditioned
guarantee: a Structural/Technical metric must never be the headline while a Business or Executive
KPI exists ANYWHERE in the ranking, tied or not.

The gate is not limited to Structural/Technical: the phase's own mission statement names Payroll
Cost — an OPERATIONAL-classed metric — as a co-equal example of the problem ("promotes
statistically-important but business-unimportant metrics (e.g. Record Count, Payroll Cost) to
executive headline status"), and Ruleset 5 ("would an executive care? If a better KPI exists,
replace the headline") is not scoped to any one class. So the trigger is "the default pick is
anything other than Executive/Business", not just "Structural/Technical" — Ruleset 1's class list
is the unconditional subset of this same mechanism, not a separate rule. This module is that gate
— inserted upstream of (and independent from) the existing tie-break, which still runs for its own,
narrower case.

v2.0 Task 1/2 — found live: this gate was a FLOOR, not a RANKING. Once a default landed in
EXECUTIVE (even wrongly — ``classify_metric``'s branch 4 auto-promoted any unauthored tier-1
metric, including a raw currency/cost additive fact, to EXECUTIVE) or BUSINESS, the gate stopped
looking entirely, even when a genuinely higher-class candidate existed elsewhere in the same
ranking. Task 2 asks for a real total order — Executive > Business > Operational > Structural >
Technical — so the gate now ALSO checks, when the default is BUSINESS, whether an EXECUTIVE
candidate exists anywhere and prefers it. (Combined with the ``classify_metric`` branch-4
tightening — unauthored tier-1 non-``DERIVED_STRATEGIC`` metrics now classify BUSINESS, not
EXECUTIVE — this is what actually lets an authored, high-importance ratio KPI outrank an
unauthored raw cost metric for headline purposes.)

Production Integration sprint (post Shadow Ranking Validation, ``GO_NO_GO_DECISION.md`` Decision
C): the BUSINESS-default branch now ALSO admits OPERATIONAL candidates into eligibility — the
widening the Headline Ranking Audit's Minimum Fix Recommendation #1 named as unsafe without richer
evidence, and which the Shadow Ranking sprint then measured (offline, unwired) as safe specifically
when gated by ``_CROSS_CLASS_MARGIN`` and scored with ``evidence_coverage``-aware
``score_business_importance``. Every other branch (EXECUTIVE-default, STRUCTURAL/TECHNICAL floor,
OPERATIONAL-default) is unchanged from Sprint 2/v2.0.
"""

from __future__ import annotations

from .classifier import classify_metric
from .importance import score_business_importance
from .models import CLASS_ORDER, NON_PROMOTABLE, PROTECTED, MetricClass

# v2.0 Task 1/2 — found live: without an available Narrative Adapter (this session's own
# environment default — EKL_NARRATIVE_ADAPTER is off), two candidates with no authored KPI both
# land in BUSINESS (branch 4's tier fallback, tightened this phase) with nothing to break the tie
# EXCEPT the raw metric_intelligence score, which still privileges a currency-additive fact
# (Payroll Cost) over a ratio KPI (Attrition Rate) by construction. A same-class swap is only
# warranted when the Business Importance Score gap is large enough to be a real signal, not score
# noise — this margin is deliberately conservative so a same-class re-rank doesn't churn headlines
# on a marginal difference across the 14-domain baseline.
_SAME_CLASS_MARGIN = 15.0

# Production Integration sprint: identical value and identical purpose to _SAME_CLASS_MARGIN,
# extended to the newly-admitted BUSINESS -> OPERATIONAL cross-class case (Change 5/6 of the
# mission brief) — this is the EXACT margin the Shadow Ranking Validation sprint measured
# (shadow_ranking/engine.py::_CROSS_CLASS_MARGIN); the brief is explicit that it must not be
# lowered without a new, separate validation pass.
_CROSS_CLASS_MARGIN = _SAME_CLASS_MARGIN


def classify_candidates(profiles, adapter) -> dict:
    return {p.name: classify_metric(p.name, p, adapter) for p in profiles}


def hierarchy_preferred_headline(all_profiles, default_name: str, adapter, bundle=None,
                                  direction_conflicts=None, evidence_coverage=None) -> str | None:
    """Returns a replacement headline name, or ``None`` when no override is warranted.

    ``all_profiles`` — every ranked ``MetricProfile`` (the full candidate universe the ranking
    produced, not just the tier-1 subset ``_headline_from_ranking`` first sorts by). ``default_name``
    — the pick that would be used absent this gate. ``direction_conflicts(bundle, default, candidate)``
    — optional guard (RC1 D-02's own ``_direction_conflicts``) so a swap never contradicts the
    executive briefing's independently-composed opening sentence; when omitted, no direction check
    is applied. ``evidence_coverage`` — optional Evidence Coverage Sprint side channel, threaded
    into every ``score_business_importance`` call below; when omitted, scoring falls back to the
    narrow ``bundle.figures``/``bundle.risks`` signals exactly as before this sprint.

    Never fabricates a replacement: when the default pick is already EXECUTIVE (nothing outranks
    it), or no strictly higher-class candidate exists anywhere in the ranking, returns ``None``
    and the caller's existing behavior stands untouched.
    """
    if not all_profiles or not default_name:
        return None
    classes = classify_candidates(all_profiles, adapter)
    default_classification = classes.get(default_name)
    if default_classification is None:
        return None
    default_class = default_classification.metric_class
    default_profile = next((p for p in all_profiles if p.name == default_name), None)

    if default_class is MetricClass.EXECUTIVE:
        eligible = []   # nothing outranks Executive by CLASS — no same-class swap above it either
    elif default_class in PROTECTED:
        # v2.0: default is BUSINESS — a real ranking (not just a floor) still checks for a
        # strictly better EXECUTIVE candidate anywhere in the ranking, tied or not, PLUS same-class
        # (Business) candidates whose Business Importance Score clears the margin below.
        # Production Integration sprint: ALSO admits OPERATIONAL candidates (Change 5), gated
        # below by _CROSS_CLASS_MARGIN (Change 6) — but ONLY when ``evidence_coverage`` is
        # supplied. This is what the Shadow Ranking Validation sprint actually measured: the
        # widening was tested exclusively with evidence-aware scoring feeding the margin check,
        # never with the narrow bundle-only signals. Callers that don't pass ``evidence_coverage``
        # (``dashboard_intelligence.widget_planner``, ``intelligence_layer.figures``) get
        # byte-identical pre-integration eligibility — this widening is not validated for them.
        allowed_classes = (MetricClass.EXECUTIVE, MetricClass.BUSINESS, MetricClass.OPERATIONAL) \
            if evidence_coverage is not None else (MetricClass.EXECUTIVE, MetricClass.BUSINESS)
        eligible = [p for p in all_profiles
                    if p.name != default_name and classes[p.name].metric_class in allowed_classes]
    elif default_class in NON_PROMOTABLE:
        # Sprint 2 — Structural/Technical (row counts, IDs, QA fields) are not business metrics at
        # all by Ruleset 1's own definition, so ANY classified business-relevant candidate is an
        # improvement — including a merely Operational one, not just Business/Executive. Traced
        # live: Manufacturing/Pipeline/Logistics/LPG all had every real operational KPI (OEE,
        # Machine Availability, Maintenance Cost's own ratio peers, Freight Spend's own rate KPIs)
        # correctly computed but classified OPERATIONAL (unauthored — no Knowledge Pack adapter
        # available, this environment's own default), so the OLD floor here (Business/Executive
        # only) found nothing to replace Record Count/a structural pick with and left it standing.
        # This does not change a BUSINESS default's eligibility (above) or an OPERATIONAL default's
        # own eligibility (below) — only widens the categorically-non-business Structural/Technical
        # floor, which needs no new weight: Operational is already, unconditionally, a real
        # business metric class ahead of Structural/Technical in Ruleset 1's own CLASS_ORDER.
        eligible = [p for p in all_profiles
                    if p.name != default_name
                    and classes[p.name].metric_class in (MetricClass.EXECUTIVE, MetricClass.BUSINESS,
                                                          MetricClass.OPERATIONAL)]
    else:
        # default is Operational — unchanged: only a strictly higher class (Business/Executive) is
        # an improvement.
        eligible = [p for p in all_profiles
                    if p.name != default_name and classes[p.name].metric_class in PROTECTED]
    if direction_conflicts is not None:
        eligible = [p for p in eligible if not direction_conflicts(bundle, default_name, p.name)]
    if not eligible:
        return None

    ranked = sorted(
        eligible,
        key=lambda p: (
            CLASS_ORDER[classes[p.name].metric_class],
            -score_business_importance(p.name, p, adapter, bundle,
                                        evidence_coverage=evidence_coverage).score,
            -p.importance_score,
            p.name,
        ),
    )
    best = ranked[0]
    best_class = classes[best.name].metric_class
    if best_class is not default_class:
        if default_class in PROTECTED and best_class is MetricClass.OPERATIONAL:
            # Change 6: the BUSINESS -> OPERATIONAL widening is a materiality-gated swap, not an
            # unconditional class improvement — mirrors the same-class margin check below exactly,
            # per the Shadow Ranking Validation sprint's own tested rule. Scores are computed here,
            # lazily, only for this branch — preserves the original function's laziness (every other
            # cross-class case never needed a score at all).
            best_score = score_business_importance(best.name, best, adapter, bundle,
                                                    evidence_coverage=evidence_coverage).score
            default_score = (score_business_importance(default_name, default_profile, adapter, bundle,
                                                        evidence_coverage=evidence_coverage).score
                             if default_profile is not None else 0.0)
            if best_score - default_score >= _CROSS_CLASS_MARGIN:
                return best.name
            return None
        return best.name   # strictly higher class (or floor case) — always an improvement
    # same class as default (both BUSINESS): only swap if the Business Importance Score gap is
    # large enough to be a real signal, not noise.
    best_score = score_business_importance(best.name, best, adapter, bundle,
                                            evidence_coverage=evidence_coverage).score
    default_score = (score_business_importance(default_name, default_profile, adapter, bundle,
                                                evidence_coverage=evidence_coverage).score
                     if default_profile is not None else 0.0)
    if best_score - default_score >= _SAME_CLASS_MARGIN:
        return best.name
    return None
