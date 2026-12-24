"""
Phase 33.8 — Recommendation Validator.

The Chinook failures:
  1. "Revenue Revenue Success Model" — template rendering artifact (metric repeated in title)
  2. "No high-growth opportunity" + "Double down on 87.5% growth" in same memo — contradiction
  3. "Investigate what powered Revenue performance" — circular (cause already known)
  4. Recommendations without evidence chains — generic advice

Rules:
  - No recommendation may contain a metric name repeated consecutively in its title/action
  - No "double down / fund growth / capitalize" recommendation when opportunities = empty
  - No "investigate" verb when the root cause is already identified in drivers
  - Every recommendation must link to at least one: finding, driver, forecast, or risk
  - Recommendations are validated against each other for internal contradiction

Integration: called from insight_graph/memo_prose.py _recommendations()
             and from presentation_builder for the recommendations slide.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


# Verbs that imply uncertainty about the cause — invalid when cause is known
_INVESTIGATIVE_VERBS = frozenset({
    "investigate", "explore", "examine", "understand", "determine",
    "identify", "find out", "assess", "analyze",
})

# Language that implies growth investment — invalid when no opportunities exist
_GROWTH_INVESTMENT_PHRASES = (
    "double down", "fund capacity", "lock in", "capitalize",
    "scale up", "invest in growth", "accelerate growth",
    "expand", "double revenue", "grow revenue",
)

# Phrase patterns that indicate template rendering artifacts
_TEMPLATE_ARTIFACT_PATTERNS = (
    re.compile(r"\b(\w+)\s+\1\b", re.IGNORECASE),  # "Revenue Revenue"
    re.compile(r"^\s*(revenue|metric|measure)\s+revenue\b", re.IGNORECASE),
)


@dataclass
class RecommendationValidationResult:
    """Result of validating one recommendation."""
    recommendation: dict
    is_valid: bool
    rejection_reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    sanitized_action: str = ""    # cleaned version of action text if fixable


def validate_recommendation(
    rec: dict,
    *,
    known_drivers: list[dict] | None = None,
    opportunities_exist: bool = True,
    opportunities_empty: bool = False,
) -> RecommendationValidationResult:
    """
    Validate a single recommendation dict.

    Args:
        rec: recommendation dict with keys: action, rationale, title, metric, etc.
        known_drivers: driver dicts from InsightGraph — if cause is known, "investigate" is wrong
        opportunities_exist: True if the analysis found any opportunities
        opportunities_empty: True if the analysis explicitly found zero opportunities

    Returns:
        RecommendationValidationResult with is_valid flag and rejection reasons.
    """
    reasons: list[str] = []
    warnings: list[str] = []

    action = _g(rec, "action") or _g(rec, "title") or ""
    rationale = _g(rec, "rationale") or ""
    metric = _g(rec, "metric") or ""

    # ── Rule 1: Template artifact detection ──────────────────────────────────────
    sanitized = _detect_and_fix_template_artifact(action, metric)
    if sanitized != action:
        warnings.append(
            f"Template artifact detected in action: '{action}' → fixed to '{sanitized}'. "
            f"Metric name was repeated (e.g., 'Revenue Revenue Success Model'). "
            f"Root cause: recommendation title template already contained metric name."
        )
        action = sanitized  # use the fixed version

    # ── Rule 2: "Investigate" when cause is already known ────────────────────────
    action_lower = action.lower()
    rationale_lower = rationale.lower()
    combined = action_lower + " " + rationale_lower

    has_investigative_verb = any(v in combined for v in _INVESTIGATIVE_VERBS)
    cause_is_known = bool(known_drivers)  # if drivers exist, we know the cause

    if has_investigative_verb and cause_is_known:
        driver_types = [_g(d, "type") or _g(d, "driver_type") for d in (known_drivers or [])]
        reasons.append(
            f"Circular recommendation: '{action[:80]}' asks leadership to investigate "
            f"when the system already identified the cause: {driver_types}. "
            f"Replace 'investigate' with an action verb: 'reinforce', 'protect', 'redirect'."
        )

    # ── Rule 3: Growth investment when no opportunities ──────────────────────────
    has_growth_language = any(phrase in combined for phrase in _GROWTH_INVESTMENT_PHRASES)
    if has_growth_language and opportunities_empty:
        reasons.append(
            f"Contradictory recommendation: '{action[:80]}' suggests growth investment "
            f"but the analysis found no growth opportunities. "
            f"A recommendation to 'double down' or 'fund growth' requires an observed "
            f"opportunity finding. Remove this recommendation or provide evidence."
        )

    # ── Rule 4: Evidence chain required ─────────────────────────────────────────
    supporting_drivers = _list(rec, "supportingDrivers")
    supporting_risks = _list(rec, "supportingRisks")
    supporting_forecasts = _list(rec, "supportingForecasts")
    observed_finding = _g(rec, "observedFinding") or _g(rec, "finding")

    has_evidence = bool(
        supporting_drivers or supporting_risks
        or supporting_forecasts or observed_finding
        or rationale  # rationale is a minimal evidence proxy
    )

    if not has_evidence:
        reasons.append(
            f"No evidence chain: '{action[:80]}' has no linked finding, driver, "
            f"risk, or forecast. Every recommendation must be traceable to data."
        )

    # ── Rule 5: Action must be specific (not generic) ────────────────────────────
    generic_phrases = (
        "improve performance", "optimize operations", "drive growth",
        "increase revenue", "reduce costs", "enhance efficiency",
        "best practices", "industry standards",
    )
    if any(g in action_lower for g in generic_phrases) and not metric:
        warnings.append(
            f"Generic recommendation detected: '{action[:80]}'. "
            f"Recommendations must name specific metrics, entities, or drivers. "
            f"'Improve performance' without a named entity or lever is not actionable."
        )

    is_valid = len(reasons) == 0

    return RecommendationValidationResult(
        recommendation=rec,
        is_valid=is_valid,
        rejection_reasons=reasons,
        warnings=warnings,
        sanitized_action=action,
    )


def validate_recommendation_set(
    recs: list[dict],
    opportunities: list | None = None,
    drivers: list | None = None,
) -> tuple[list[dict], list[str]]:
    """
    Validate a full set of recommendations, checking for internal contradictions.

    Returns (valid_recs, all_rejection_reasons).
    """
    opportunities = opportunities or []
    drivers = drivers or []
    opportunities_empty = len(opportunities) == 0

    valid: list[dict] = []
    all_reasons: list[str] = []

    for rec in recs:
        result = validate_recommendation(
            rec,
            known_drivers=drivers if drivers else None,
            opportunities_empty=opportunities_empty,
        )
        if result.is_valid:
            # Use sanitized action if it was fixed
            if result.sanitized_action and result.sanitized_action != _g(rec, "action"):
                rec = {**rec, "action": result.sanitized_action}
            valid.append(rec)
        else:
            all_reasons.extend(result.rejection_reasons)

    # ── Cross-rec contradiction: "no opportunity" + growth investment ────────────
    actions = [(_g(r, "action") or "").lower() for r in valid]
    has_growth = any(
        any(phrase in a for phrase in _GROWTH_INVESTMENT_PHRASES) for a in actions
    )
    has_protect = any(
        any(phrase in a for phrase in ("preserve", "protect", "hold course", "no intervention"))
        for a in actions
    )
    if has_growth and has_protect and opportunities_empty:
        all_reasons.append(
            "Cross-recommendation contradiction: the set contains both growth-investment "
            "language and 'protect/preserve' language when no opportunities were found. "
            "These are mutually exclusive strategic postures on the same data."
        )
        # Remove the growth recommendations from valid set
        valid = [
            r for r in valid
            if not any(
                phrase in (_g(r, "action") or "").lower()
                for phrase in _GROWTH_INVESTMENT_PHRASES
            )
        ]

    return valid, all_reasons


# ── Helpers ───────────────────────────────────────────────────────────────────────

def _detect_and_fix_template_artifact(action: str, metric: str) -> str:
    """
    Detect and fix template rendering artifacts like "Revenue Revenue Success Model".

    If action starts with the metric name followed by itself (or metric name
    appears twice consecutively), deduplicate.
    """
    if not action or not metric:
        return action

    # Pattern: "{metric} {metric} Something" → "{metric} Something"
    metric_escaped = re.escape(metric.strip())
    doubled_pattern = re.compile(
        rf"^({metric_escaped})\s+\1\s*", re.IGNORECASE
    )
    fixed = doubled_pattern.sub(rf"\1 ", action).strip()

    # Also catch generic doubling ("Revenue Revenue")
    doubled_any = re.compile(r"\b(\w+)\s+\1\b", re.IGNORECASE)
    fixed = doubled_any.sub(r"\1", fixed).strip()

    return fixed


def _g(obj, attr) -> str | None:
    if isinstance(obj, dict):
        v = obj.get(attr)
    else:
        v = getattr(obj, attr, None)
    if v is None:
        return None
    return str(v).strip() or None


def _list(obj, attr) -> list:
    v = obj.get(attr) if isinstance(obj, dict) else getattr(obj, attr, None)
    return list(v) if v else []
