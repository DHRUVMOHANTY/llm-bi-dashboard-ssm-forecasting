"""
Rendering rules (Step 3) — how each semantic type should be scaled and displayed.

This is where the mission's headline bug actually lives and gets fixed: a RATIO (a stored
fraction, 0.1154 = 11.54%) must be scaled ×100 before display; a PERCENTAGE (already stored
in percentage points, 11.54 = 11.54%) must NOT be scaled again. The pre-existing KPI widget
builder (``query_dashboard/builder.py``) scaled on the WRONG condition — ``if fmt ==
"percent": value *= 100.0`` — which is backwards: ``semantic_parser.measure_detector.
_format_hint`` only ever assigns "percent" (as opposed to "ratio") once a column's values are
ALREADY above 1.0, i.e. already percentage-point scale. Scaling those again is exactly
11.54 -> 1154, 88.69 -> 8869, 4.47 -> 447 — the three examples this sprint's brief opens with.
This module centralizes the correct mapping ONCE so every caller gets it right by construction
instead of re-deriving (and re-getting-backwards) the same condition.
"""
from __future__ import annotations

from .models import RenderRule, SemanticType

_RULES: dict[SemanticType, RenderRule] = {
    SemanticType.CURRENCY: RenderRule(SemanticType.CURRENCY, "currency", scale_factor=1.0,
                                      decimals=0, unit_label="currency"),
    SemanticType.PERCENTAGE: RenderRule(SemanticType.PERCENTAGE, "percent", scale_factor=1.0,
                                        decimals=1, unit_suffix="%", unit_label="percent"),
    # The one place a genuine 0-1 fraction gets scaled up to percentage points.
    SemanticType.RATIO: RenderRule(SemanticType.RATIO, "percent", scale_factor=100.0,
                                   decimals=1, unit_suffix="%", unit_label="percent"),
    SemanticType.COUNT: RenderRule(SemanticType.COUNT, "compact", scale_factor=1.0,
                                   decimals=0, unit_label="count"),
    SemanticType.INDEX: RenderRule(SemanticType.INDEX, "number", scale_factor=1.0,
                                   decimals=1, unit_label="index"),
    SemanticType.DURATION: RenderRule(SemanticType.DURATION, "number", scale_factor=1.0,
                                      decimals=1, unit_suffix=" days", unit_label="days"),
    SemanticType.BOOLEAN: RenderRule(SemanticType.BOOLEAN, "number", scale_factor=1.0,
                                     decimals=0, unit_label="yes/no"),
    SemanticType.SCORE: RenderRule(SemanticType.SCORE, "number", scale_factor=1.0,
                                   decimals=1, unit_suffix=" / 10", unit_label="score"),
    # Unknown/forecast-only: pass through unscaled — never guess a scale factor with no signal.
    SemanticType.FORECAST_ONLY: RenderRule(SemanticType.FORECAST_ONLY, "number", scale_factor=1.0,
                                           decimals=1, unit_label=""),
    SemanticType.UNKNOWN: RenderRule(SemanticType.UNKNOWN, "number", scale_factor=1.0,
                                     decimals=1, unit_label=""),
}

_DURATION_UNIT_SUFFIX = {"days": " days", "hours": " hrs", "minutes": " min", "seconds": " sec"}


def render_rule_for(semantic_type: SemanticType, *, ekl_unit: str | None = None) -> RenderRule:
    """The rule for a type — DURATION's suffix/label is refined from the authored EKL unit
    (hours/minutes/days) when one was resolved; every other type's rule is fixed."""
    rule = _RULES[semantic_type]
    if semantic_type is SemanticType.DURATION and ekl_unit:
        u = ekl_unit.strip().lower()
        suffix = _DURATION_UNIT_SUFFIX.get(u, f" {u}")
        return RenderRule(rule.semantic_type, rule.legacy_format, rule.scale_factor,
                          rule.decimals, suffix, u)
    return rule


def render_display_value(raw_value: float, rule: RenderRule) -> float:
    """The scaled value ready for the existing legacy formatter (``formatCurrency``/
    ``formatPercent``/``formatNumber`` on the frontend, which apply NO further scaling)."""
    return raw_value * rule.scale_factor
