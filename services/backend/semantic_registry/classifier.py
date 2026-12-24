"""
Semantic type inference (Step 2).

Priority order — "never rely on metric name alone if metadata exists":

  1. Enterprise Knowledge Layer (authored ``expected_units`` / ``format`` on the KPI record) —
     the richest, human-authored signal. Reused read-only via ``business_plausibility.
     constraints.find_authored_kpi`` — the SAME KPI lookup Business Plausibility's own range
     checker already uses (Ruleset 1/6), not a second, disconnected resolution.
  2. ``metric_intelligence``'s own ``MetricRole``/``format_hint`` (Phase 22) — already computed
     for every measure during ranking; a statistical/structural signal, not a name guess.
  3. Name/alias keyword heuristics — the same spirit as ``semantic_parser.measure_detector``'s
     keyword tables, extended with the finer-grained types (Index/Duration/Boolean/Score) that
     detector's 4-way format_hint doesn't distinguish.
  4. Unknown — never fabricated when no signal fires.
"""
from __future__ import annotations

import re

from .models import SemanticClassification, SemanticType

# ── Step 2, tier 1: EKL expected_units → semantic type ────────────────────────────────
_UNIT_TO_TYPE: dict[str, SemanticType] = {
    "percent": SemanticType.PERCENTAGE, "percent_equivalent": SemanticType.PERCENTAGE,
    "index": SemanticType.INDEX,
    "count": SemanticType.COUNT,
    "days": SemanticType.DURATION, "hours": SemanticType.DURATION, "minutes": SemanticType.DURATION,
    "seconds": SemanticType.DURATION,
    "currency": SemanticType.CURRENCY, "usd": SemanticType.CURRENCY, "inr": SemanticType.CURRENCY,
}

# ── Step 2, tier 3: name/alias keyword tables (finer-grained than measure_detector's 4-way split) ──
_SCORE_KW = ("score", "nps", "csat", "rating", "satisfaction")
_DURATION_KW = ("days", "hours", "minutes", "duration", "tenure", "time_to", "cycle_time",
                "turnaround", "downtime", "dwell", "age")
_BOOLEAN_KW = ("is_", "has_", "_flag", "active", "enabled")
_INDEX_KW = ("index", "productivity_index", "efficiency_index")
_COUNT_KW = ("count", "number", "num_", "headcount", "quantity", "units", "orders",
             "customers", "employees", "tickets", "records", "transactions")
_PERCENT_KW = ("rate", "ratio", "pct", "percent", "percentage", "share", "utilization",
               "attrition", "retention", "absenteeism", "churn", "conversion", "growth")
_CURRENCY_KW = ("revenue", "cost", "price", "spend", "budget", "payroll", "profit",
                "income", "expense", "salary", "amount")


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9_]", "_", name.lower().strip())


def _keyword_type(norm: str) -> tuple[SemanticType, str] | None:
    if any(norm.startswith(kw) or f"_{kw}" in norm for kw in _BOOLEAN_KW):
        return SemanticType.BOOLEAN, "name matches a boolean/flag pattern"
    if any(kw in norm for kw in _SCORE_KW):
        return SemanticType.SCORE, "name matches a score/rating pattern"
    if any(kw in norm for kw in _INDEX_KW):
        return SemanticType.INDEX, "name matches an index pattern"
    if any(kw in norm for kw in _DURATION_KW):
        return SemanticType.DURATION, "name matches a duration/time pattern"
    if any(kw in norm for kw in _PERCENT_KW):
        return SemanticType.PERCENTAGE, "name matches a percentage/rate pattern"
    if any(kw in norm for kw in _CURRENCY_KW):
        return SemanticType.CURRENCY, "name matches a currency pattern"
    if any(kw in norm for kw in _COUNT_KW):
        return SemanticType.COUNT, "name matches a count pattern"
    return None


def _from_ekl(name: str, adapter) -> SemanticClassification | None:
    try:
        from business_plausibility.constraints import find_authored_kpi
    except Exception:
        return None
    kpi = find_authored_kpi(name, adapter)
    if kpi is None:
        return None
    units = (getattr(kpi, "expected_units", "") or "").strip().lower()
    if units in _UNIT_TO_TYPE:
        t = _UNIT_TO_TYPE[units]
        return SemanticClassification(
            name=name, semantic_type=t, confidence=0.95, source="ekl",
            reasons=(f"authored EKL expected_units={units!r} on KPI {kpi.name!r}",))
    fmt = (getattr(kpi, "format", "") or "").strip().lower()
    if fmt == "percent":
        return SemanticClassification(name=name, semantic_type=SemanticType.PERCENTAGE,
                                      confidence=0.85, source="ekl",
                                      reasons=(f"authored EKL format={fmt!r} on KPI {kpi.name!r}",))
    if fmt == "currency":
        return SemanticClassification(name=name, semantic_type=SemanticType.CURRENCY,
                                      confidence=0.85, source="ekl",
                                      reasons=(f"authored EKL format={fmt!r} on KPI {kpi.name!r}",))
    return None


def _from_metric_intelligence(name: str, profile, format_hint: str | None) -> SemanticClassification | None:
    if profile is not None:
        try:
            from metric_intelligence.models import MetricRole
        except Exception:
            MetricRole = None  # noqa: N806
        if MetricRole is not None:
            role = getattr(profile, "role", None)
            if role is MetricRole.COUNT:
                return SemanticClassification(name=name, semantic_type=SemanticType.COUNT,
                                              confidence=0.75, source="metric_intelligence",
                                              reasons=("metric_intelligence role=COUNT",))
            if role in (MetricRole.CURRENCY_ADDITIVE, MetricRole.DERIVED_STRATEGIC):
                fh = getattr(profile, "format_hint", format_hint)
                if fh == "currency":
                    return SemanticClassification(name=name, semantic_type=SemanticType.CURRENCY,
                                                  confidence=0.75, source="metric_intelligence",
                                                  reasons=(f"metric_intelligence role={role.value}, "
                                                           f"format_hint=currency",))
            if role is MetricRole.RATIO:
                # metric_intelligence's own docstring: "a derived ratio (Margin %) —
                # recomposed" — these are ALWAYS a computed quotient (profit / revenue),
                # a raw 0-1-ish fraction by construction, regardless of what format_hint
                # string was attached when the measure was synthesized
                # (semantic_model.derived_metrics hardcodes "percent" on Margin % even
                # though its value is never pre-scaled — found live: Margin % = 0.13
                # would otherwise render as "0.13%" instead of "13%"). MetricRole.RATIO
                # is a stronger, construction-time signal than that string, so it wins.
                return SemanticClassification(name=name, semantic_type=SemanticType.RATIO,
                                              confidence=0.8, source="metric_intelligence",
                                              reasons=("metric_intelligence role=RATIO — a "
                                                       "derived/recomposed ratio, always a "
                                                       "raw fraction regardless of its "
                                                       "format_hint string",))
    if format_hint == "ratio":
        return SemanticClassification(name=name, semantic_type=SemanticType.RATIO,
                                      confidence=0.7, source="format_hint",
                                      reasons=("semantic_parser format_hint=ratio (fraction 0-1)",))
    if format_hint == "percent":
        return SemanticClassification(name=name, semantic_type=SemanticType.PERCENTAGE,
                                      confidence=0.65, source="format_hint",
                                      reasons=("semantic_parser/metric_engine format_hint=percent",))
    if format_hint == "currency":
        return SemanticClassification(name=name, semantic_type=SemanticType.CURRENCY,
                                      confidence=0.65, source="format_hint",
                                      reasons=("format_hint=currency",))
    return None


def classify_semantic_type(name: str, *, profile=None, format_hint: str | None = None,
                           adapter=None) -> SemanticClassification:
    """One semantic type for ``name`` (Step 1/2), highest-priority signal that fires wins.
    Never returns more than one type; never fabricates a type with no supporting signal."""
    ekl = _from_ekl(name, adapter)
    if ekl is not None:
        return ekl

    mi = _from_metric_intelligence(name, profile, format_hint)
    if mi is not None:
        return mi

    norm = _norm(name)
    kw = _keyword_type(norm)
    if kw is not None:
        t, reason = kw
        return SemanticClassification(name=name, semantic_type=t, confidence=0.5,
                                      source="name_keyword", reasons=(reason,))

    return SemanticClassification(name=name, semantic_type=SemanticType.UNKNOWN, confidence=0.2,
                                  source="default",
                                  reasons=("no EKL authoring, no metric_intelligence signal, "
                                           "no name-keyword match",))
