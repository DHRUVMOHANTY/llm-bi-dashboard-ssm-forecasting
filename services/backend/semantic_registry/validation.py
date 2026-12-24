"""
Semantic validation rules (Step 4/5).

Range resolution reuses ``business_plausibility.constraints.resolve_range``/``find_authored_kpi``
read-only (the SAME authored ``expected_range`` Business Plausibility's own Ruleset 1/6 range
checker already reads — no second, disconnected convention). Business Plausibility's checker
validates the bundle's FigureRegistry (feeds insights/narrative); this module validates whatever
value a KPI widget is about to RENDER — a different pipeline stage, the one this sprint's bug
report (Attrition Rate = 1154%) actually came from. Both are legitimate and neither duplicates
the other's job — see SEMANTIC_REGISTRY.md.

Warnings never crash generation: every function here is a pure, exception-free computation
over already-known values; nothing here can fail generation the way a query or forecast can.
"""
from __future__ import annotations

from .models import SemanticType, SemanticWarning, ValidationRange

# Step 4 type defaults — used only when no authored EKL range resolves. Deliberately
# unconstrained (None, None) for types with no safely-generalizable bound (Index/Score can
# legitimately run 0-10, 0-100, 0-1000 depending on the metric) rather than fabricating one.
_TYPE_DEFAULT_RANGE: dict[SemanticType, tuple[float | None, float | None, str]] = {
    SemanticType.PERCENTAGE: (0.0, 100.0, "0-100%"),
    SemanticType.RATIO: (0.0, 100.0, "0-100% (after scaling)"),
    SemanticType.COUNT: (0.0, None, ">= 0"),
    SemanticType.CURRENCY: (0.0, None, ">= 0"),
    SemanticType.DURATION: (0.0, None, ">= 0"),
    SemanticType.BOOLEAN: (0.0, 1.0, "0 or 1"),
    SemanticType.INDEX: (None, None, "no fixed bound"),
    SemanticType.SCORE: (None, None, "no fixed bound"),
    SemanticType.FORECAST_ONLY: (None, None, "no fixed bound"),
    SemanticType.UNKNOWN: (None, None, "no fixed bound"),
}

# Types the ROI/contribution-style "may exceed 100%" carve-out applies to when the metric's
# own name signals it (Step 4's ROI/Contribution examples) — checked before the flat 0-100
# default so a legitimately-unbounded percentage metric isn't flagged as impossible.
_UNBOUNDED_PERCENT_NAME_HINTS = ("roi", "return on investment", "contribution", "growth",
                                 "variance", "yoy", "index")


def expected_range_for(name: str, semantic_type: SemanticType, *, adapter=None,
                       legacy_format: str = "number") -> ValidationRange:
    """Step 4 — the plausible range for ``name``. Authored EKL range first (reused, not
    re-parsed); this semantic type's own default second; unconstrained otherwise."""
    try:
        from business_plausibility.constraints import find_authored_kpi, resolve_range
        kpi = find_authored_kpi(name, adapter)
        bound = resolve_range(name, legacy_format, adapter)
        if bound is not None:
            authored = bool(kpi is not None and getattr(kpi, "expected_range", ""))
            lo, hi = bound
            desc = f"[{lo if lo is not None else '-inf'} .. {hi if hi is not None else '+inf'}]"
            return ValidationRange(semantic_type, lo, hi,
                                   source="ekl" if authored else "type_default", description=desc)
    except Exception:
        pass

    lname = name.lower()
    if semantic_type in (SemanticType.PERCENTAGE, SemanticType.RATIO) and \
            any(h in lname for h in _UNBOUNDED_PERCENT_NAME_HINTS):
        return ValidationRange(semantic_type, None, None, source="type_default",
                               description="unbounded (ROI/contribution/growth-style metric)")

    lo, hi, desc = _TYPE_DEFAULT_RANGE.get(semantic_type, (None, None, "no fixed bound"))
    return ValidationRange(semantic_type, lo, hi, source="type_default", description=desc)


# ── Step 5: semantic warnings ─────────────────────────────────────────────────────────

_CURRENCY_NAME_HINTS = ("cost", "revenue", "payroll", "salary", "price", "spend", "budget",
                        "expense", "profit", "income", "amount")
_NON_PERCENT_TYPES = (SemanticType.INDEX, SemanticType.SCORE, SemanticType.COUNT,
                      SemanticType.DURATION)


def check_unit_mismatch(name: str, semantic_type: SemanticType) -> SemanticWarning | None:
    """'Payroll = 42%' → Incorrect unit: the metric's own name says currency, its assigned
    type says percentage/ratio."""
    lname = name.lower()
    if semantic_type in (SemanticType.PERCENTAGE, SemanticType.RATIO) and \
            any(h in lname for h in _CURRENCY_NAME_HINTS):
        return SemanticWarning(
            metric=name, code="incorrect_unit",
            message=f"{name} looks like a currency metric by name but is classified as a "
                    f"percentage — incorrect unit.")
    return None


def check_format_mismatch(name: str, semantic_type: SemanticType,
                          legacy_format: str) -> SemanticWarning | None:
    """'Productivity Index = 140%' → suggest the index should not use percentage formatting."""
    if semantic_type in _NON_PERCENT_TYPES and legacy_format == "percent":
        return SemanticWarning(
            metric=name, code="format_mismatch",
            message=f"{semantic_type.value.title()} should not use percentage formatting.",
            severity="info")
    return None


def check_range(name: str, semantic_type: SemanticType, value: float,
                rng: ValidationRange) -> SemanticWarning | None:
    """'Retention = 8869%' → Impossible percentage (or the type-appropriate equivalent)."""
    lo, hi = rng.low, rng.high
    if lo is None and hi is None:
        return None
    if (lo is not None and value < lo) or (hi is not None and value > hi):
        if semantic_type in (SemanticType.PERCENTAGE, SemanticType.RATIO):
            msg = f"{name} = {value:g}% is outside the plausible range {rng.description} — impossible percentage."
        else:
            msg = f"{name} = {value:g} is outside the plausible range {rng.description}."
        return SemanticWarning(metric=name, code="impossible_range", message=msg)
    return None


def validate(name: str, semantic_type: SemanticType, legacy_format: str, value: float | None,
            rng: ValidationRange) -> SemanticWarning | None:
    """One warning, most specific first — a mismatch matters even before a range is checked,
    since a wrongly-typed metric's "range" isn't meaningful in the first place. Returns None
    when nothing is wrong (or nothing is checkable)."""
    w = check_unit_mismatch(name, semantic_type)
    if w is not None:
        return w
    w = check_format_mismatch(name, semantic_type, legacy_format)
    if w is not None:
        return w
    if value is not None:
        w = check_range(name, semantic_type, value, rng)
        if w is not None:
            return w
    return None
