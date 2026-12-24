"""
Phase 66B Ruleset 7 — Confidence Derivation.

"Confidence must explain WHY" — Decision Intelligence (Phase 37, ``decision_intelligence/
confidence.py``) already does this for its own decision-confidence score (``DecisionConfidence.
reasons``); this module does the equivalent for the PLAUSIBILITY layer specifically: an overall
score plus one itemized reason per category of finding, so a bare percentage never ships alone.
Starts from the decision package's own confidence score when available (reused, not recomputed)
and applies named, capped penalties per plausibility category — never an opaque adjustment.
"""

from __future__ import annotations

from .models import (
    RULE_BUSINESS_SEMANTICS,
    RULE_DERIVED_KPI,
    RULE_DOMAIN_CONSTRAINT,
    RULE_FORECAST_PLAUSIBILITY,
    RULE_METRIC_RANGE,
    RULE_NARRATIVE_DUPLICATION,
    SEVERITY_HIGH,
    PlausibilityIssue,
)

# Named, capped penalties per category — deterministic, no hidden weighting.
_PENALTY_INVALID_KPI = 15.0        # per invalid/out-of-range metric (Rulesets 1 + 6)
_PENALTY_NOT_COMPUTABLE = 15.0     # per non-finite derived KPI (Ruleset 2)
_PENALTY_SEMANTIC = 8.0            # per unsupported semantic jump (Ruleset 3)
_PENALTY_FORECAST = 10.0           # per under-evidenced large forecast (Ruleset 4)
_PENALTY_DUPLICATION = 3.0         # per duplicated/circular statement (Ruleset 5)
_MIN_SCORE = 5.0


def derive_confidence(issues: list[PlausibilityIssue],
                      decision_pkg=None) -> tuple[float, list[str]]:
    """Returns ``(score, reasons)`` — reasons always non-empty when the score is anything other
    than a clean 100, and always includes at least one positive reason when there are zero
    findings, matching the "never expose a bare percentage" requirement."""
    dc = getattr(decision_pkg, "decision_confidence", None)
    base = getattr(dc, "score", None)
    score = float(base) if base is not None else 100.0
    reasons: list[str] = []
    if dc is not None and getattr(dc, "reasons", None):
        reasons.append(f"Decision confidence base: {getattr(dc, 'label', '')} "
                        f"({score:.0f}/100) — {dc.reasons[0]}")

    range_issues = [i for i in issues if i.rule in (RULE_METRIC_RANGE, RULE_DOMAIN_CONSTRAINT)]
    if range_issues:
        score -= _PENALTY_INVALID_KPI * len(range_issues)
        reasons.append(f"✓ {len(range_issues)} invalid KPI value(s) removed "
                        f"({', '.join(sorted({i.subject for i in range_issues}))})")

    computability_issues = [i for i in issues if i.rule == RULE_DERIVED_KPI]
    if computability_issues:
        score -= _PENALTY_NOT_COMPUTABLE * len(computability_issues)
        reasons.append(f"✓ {len(computability_issues)} derived KPI(s) marked NOT COMPUTABLE "
                        f"({', '.join(sorted({i.subject for i in computability_issues}))})")

    semantic_issues = [i for i in issues if i.rule == RULE_BUSINESS_SEMANTICS]
    if semantic_issues:
        score -= _PENALTY_SEMANTIC * len(semantic_issues)
        reasons.append(f"✓ Weak semantic evidence — {len(semantic_issues)} unsupported claim(s) "
                        "found and excluded from the confidence basis")

    forecast_issues = [i for i in issues if i.rule == RULE_FORECAST_PLAUSIBILITY]
    if forecast_issues:
        score -= _PENALTY_FORECAST * len(forecast_issues)
        reasons.append(f"✓ Forecast uncertainty — {len(forecast_issues)} large forecast(s) lack "
                        "full supporting evidence")

    dup_issues = [i for i in issues if i.rule == RULE_NARRATIVE_DUPLICATION]
    if dup_issues:
        score -= _PENALTY_DUPLICATION * len(dup_issues)
        reasons.append(f"✓ {len(dup_issues)} duplicated/circular statement(s) flagged")

    if not issues:
        reasons.append("✓ No plausibility issues found across metric ranges, derived KPIs, "
                        "semantic claims, forecasts, or narrative text")

    high_count = sum(1 for i in issues if i.severity == SEVERITY_HIGH)
    if high_count:
        reasons.append(f"✓ Cross-surface contradiction risk — {high_count} high-severity finding(s) "
                        "would otherwise have reached the Dashboard/Presentation/Memo unfiltered")

    score = max(_MIN_SCORE, min(100.0, score))
    return round(score, 1), reasons
