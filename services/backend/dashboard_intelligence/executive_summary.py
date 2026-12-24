"""
Executive summary & insight diversification (Phase 22.5, slice 6).

The briefing layer that sits ABOVE the dashboard: one short executive summary plus a set
of *diverse* insights, so the dashboard opens telling a story rather than repeating the
same revenue observation five times.

Two deterministic pieces, both consuming only existing semantic-runtime outputs:

1. **Executive summary** (3–5 sentences) assembled from Metric Intelligence (what leads),
   Time Intelligence (the trend), Narrative Polarity (the honest frame), and
   ForecastConfidence (the outlook). Polarity-guarded — a steady business reads as steady;
   we never manufacture urgency.

2. **Insight diversification** — each finding is categorised (Growth/Risk/Opportunity/
   Forecast/Customer/Product/Geography/Inventory) and selected by
   ``score = importance × confidence × diversity`` (greedy), so one story can't dominate
   and near-duplicates are suppressed. Risk insights only surface when polarity allows.
"""
from __future__ import annotations

import re
from enum import Enum

from pydantic import BaseModel, Field

from .intent import _kw_match


class InsightCategory(str, Enum):
    GROWTH = "growth"
    RISK = "risk"
    OPPORTUNITY = "opportunity"
    FORECAST = "forecast"
    CUSTOMER = "customer"
    PRODUCT = "product"
    GEOGRAPHY = "geography"
    INVENTORY = "inventory"
    GENERAL = "general"


# Dimension/column vocabulary → category (word-start match, connector-agnostic).
_GEO_KW = ("country", "region", "city", "state", "province", "territory", "continent", "geo")
_CUST_KW = ("customer", "client", "account", "segment", "buyer", "cohort")
_PROD_KW = ("product", "category", "sku", "item", "brand", "catalog")
_INV_KW = ("stock", "inventory", "reorder", "on hand", "on order", "warehouse")
_NEG_SEV = {"negative", "warning", "critical"}


class CategorizedFinding(BaseModel):
    category: str
    title: str
    detail: str
    severity: str | None = None
    score: float = 0.0
    column: str | None = None
    dimension: str | None = None


class ExecutiveBriefing(BaseModel):
    """The briefing block + explainability (req #6)."""
    summary: str
    summary_reason: str = ""
    selected: list[CategorizedFinding] = Field(default_factory=list)
    excluded: list[CategorizedFinding] = Field(default_factory=list)
    diversity_score: float = 0.0
    polarity: str | None = None


def categorize_finding(f) -> InsightCategory:
    """Classify a finding by its primary semantic — forecast → domain dimension → polarity.
    Domain (geo/customer/product/inventory) takes precedence over generic growth/risk so a
    'revenue by region' lands in GEOGRAPHY, while a dimensionless 'revenue up 5%' is GROWTH."""
    kind = (getattr(f, "kind", "") or "").lower()
    if kind == "forecast":
        return InsightCategory.FORECAST
    hay = f"{getattr(f, 'dimension', '') or ''} {getattr(f, 'column', '') or ''}".lower()
    if any(_kw_match(hay, k) for k in _INV_KW):
        return InsightCategory.INVENTORY
    if any(_kw_match(hay, k) for k in _GEO_KW):
        return InsightCategory.GEOGRAPHY
    if any(_kw_match(hay, k) for k in _CUST_KW):
        return InsightCategory.CUSTOMER
    if any(_kw_match(hay, k) for k in _PROD_KW):
        return InsightCategory.PRODUCT
    sev = (getattr(f, "severity", "") or "").lower()
    mag = getattr(f, "magnitude_pct", None)
    if sev in _NEG_SEV or (mag is not None and mag < 0):
        return InsightCategory.RISK
    if kind in ("correlation", "seasonality") or "outlier" in (getattr(f, "signal_type", "") or ""):
        return InsightCategory.OPPORTUNITY
    if mag is not None and mag > 0:
        return InsightCategory.GROWTH
    return InsightCategory.GENERAL


def diversify_insights(findings, polarity, limit: int = 5):
    """Greedy diverse selection: score = importance × confidence × diversity, polarity-gated.

    Returns (selected, excluded, diversity_score). A category repeats at a steep discount
    and a near-duplicate story (same column+dimension) is suppressed, so the briefing spans
    categories instead of restating one metric."""
    allows_risk = polarity is None or polarity.allows_risk_framing()
    allows_growth = polarity is None or polarity.allows_growth_framing()

    cands = []
    for f in (findings or []):
        cat = categorize_finding(f)
        cands.append({
            "f": f, "cat": cat,
            "importance": min(max(getattr(f, "score", 0.0) / 100.0, 0.0), 1.0),
            "story": ((getattr(f, "column", "") or ""), (getattr(f, "dimension", "") or "")),
        })

    selected: list[dict] = []
    used_cat: dict[str, int] = {}
    used_story: set = set()
    used_cat_col: set = set()
    _FLOOR = 0.06               # stop padding the briefing with near-duplicate observations

    def _polarity_gate(cat: InsightCategory) -> float:
        if cat is InsightCategory.RISK:
            return 1.0 if allows_risk else 0.2
        if cat in (InsightCategory.GROWTH, InsightCategory.OPPORTUNITY):
            return 1.0 if allows_growth else 0.55
        return 1.0

    remaining = list(cands)
    while remaining and len(selected) < limit:
        best, best_score = None, -1.0
        for c in remaining:
            div = 0.35 ** used_cat.get(c["cat"].value, 0)
            if c["story"] in used_story and c["story"] != ("", ""):
                div *= 0.05                                   # exact duplicate story
            # Same category + same measure = the same observation retold (Revenue by region
            # then Revenue by country) — suppress so the briefing doesn't repeat itself.
            if (c["cat"].value, c["story"][0]) in used_cat_col and c["story"][0]:
                div *= 0.15
            s = c["importance"] * 1.0 * div * _polarity_gate(c["cat"])
            if s > best_score:
                best, best_score = c, s
        if best is None or best_score < _FLOOR:
            break                                             # no diverse insight left worth adding
        selected.append(best)
        remaining.remove(best)
        used_cat[best["cat"].value] = used_cat.get(best["cat"].value, 0) + 1
        used_story.add(best["story"])
        used_cat_col.add((best["cat"].value, best["story"][0]))

    distinct = len({c["cat"].value for c in selected})
    diversity_score = round(distinct / len(selected), 3) if selected else 0.0
    to_cf = lambda c: CategorizedFinding(
        category=c["cat"].value, title=getattr(c["f"], "title", "") or "",
        detail=getattr(c["f"], "detail", "") or "", severity=getattr(c["f"], "severity", None),
        score=getattr(c["f"], "score", 0.0), column=getattr(c["f"], "column", None),
        dimension=getattr(c["f"], "dimension", None))
    return [to_cf(c) for c in selected], [to_cf(c) for c in remaining], diversity_score


# ── summary assembly ───────────────────────────────────────────────────────────────

def _fmt(value: float | None, fmt: str = "number") -> str:
    if value is None:
        return "—"
    v = float(value)
    if fmt == "percent":
        return f"{v:.1f}%"
    sign = "-" if v < 0 else ""
    a = abs(v)
    if a >= 1e9:
        body = f"{a / 1e9:.1f}B"
    elif a >= 1e6:
        body = f"{a / 1e6:.1f}M"
    elif a >= 1e3:
        body = f"{a / 1e3:.1f}K"
    else:
        body = f"{a:.0f}"
    return f"{sign}{'$' if fmt == 'currency' else ''}{body}"


def build_executive_summary(
    headline, headline_value, headline_format, grain, fb, time_signal, forecasts,
) -> tuple[str, str]:
    """Assemble the 3–5 sentence executive summary + a one-line reason. Polarity-guarded."""
    polarity = fb.polarity
    pol = polarity.polarity.value if polarity else "neutral"
    sentences: list[str] = []
    used = []

    # 1) performance
    if headline and headline_value is not None:
        sentences.append(f"{headline} stands at {_fmt(headline_value, headline_format)}.")
        used.append("performance")

    # 2) growth / decline (polarity-guarded — never manufacture urgency)
    delta = getattr(time_signal, "delta_pct", None) if time_signal else None
    period = getattr(time_signal, "period_label", "vs the prior period") if time_signal else None
    if delta is not None and headline:
        if pol == "positive" and delta >= 0:
            sentences.append(f"{headline} is up {abs(delta):.1f}% {period}, a healthy trajectory.")
        elif pol == "negative" and delta < 0:
            sentences.append(f"{headline} is down {abs(delta):.1f}% {period}, which needs attention.")
        else:
            sentences.append(f"{headline} is broadly stable ({delta:+.1f}% {period}).")
        used.append("growth")

    # 3) key driver (top non-forecast finding)
    driver = next((f for f in (fb.findings or []) if (getattr(f, "kind", "") or "") != "forecast"), None)
    if driver is not None and getattr(driver, "detail", ""):
        sentences.append(driver.detail.rstrip(".") + ".")
        used.append("driver")

    # 4) forecast outlook
    fc = (forecasts or {}).get(headline)
    if fc is not None and getattr(fc, "renderable", False) and fc.projected_growth_pct is not None:
        direction = "grow" if fc.projected_growth_pct >= 0 else "decline"
        sentences.append(
            f"Looking ahead, {headline} is projected to {direction} {abs(fc.projected_growth_pct):.1f}% "
            f"over the next {fc.horizon} {fc.grain}s ({fc.quality_label} confidence).")
        used.append("forecast")

    # 5) posture (only if we still have room — keep to ≤5 sentences)
    posture = {"positive": "a growth posture", "negative": "a risk posture",
               "mixed": "a mixed posture", "neutral": "a steady posture"}.get(pol, "a steady posture")
    if len(sentences) < 5:
        sentences.append(f"Overall, the business is in {posture}.")
        used.append("posture")

    summary = " ".join(sentences[:5])
    reason = f"summary from {', '.join(used)}; polarity={pol}"
    return summary, reason


def build_executive_briefing(
    *, headline, headline_value, headline_format, grain, fb, time_signal, forecasts, limit=5,
) -> ExecutiveBriefing:
    summary, reason = build_executive_summary(
        headline, headline_value, headline_format, grain, fb, time_signal, forecasts)
    selected, excluded, diversity = diversify_insights(fb.findings, fb.polarity, limit=limit)
    return ExecutiveBriefing(
        summary=summary, summary_reason=reason, selected=selected, excluded=excluded,
        diversity_score=diversity,
        polarity=(fb.polarity.polarity.value if fb.polarity else None))
