"""
Phase 37.5 — Cost of inaction.

The single most-requested executive lens and the genuinely NEW reasoning here: nothing in the
existing stack states "what happens if you do nothing". We synthesise it from material the
package already has — the forecast (decline = erosion), the stasis verdict (flat = the growth
engine never arrives), and the lead risk — never inventing a number.

Honesty rules: a flat business's cost of inaction is "continued stagnation" (an opportunity
cost, not a fabricated decline); a stable business with a positive outlook gets a low-severity
"limited near-term erosion" rather than a manufactured threat (37.12).
"""
from __future__ import annotations

from .models import InactionRisk


def _forecast_growth(metric, figures, forecasts):
    """(growth_pct, horizon, grain, quality_label) from figures/forecasts — read only."""
    fig = None
    if figures is not None and metric:
        getter = getattr(figures, "get", None)
        if callable(getter):
            try:
                fig = figures.get(metric)
            except Exception:
                fig = None
        else:
            fig = _g(figures, metric)
    growth = _g(fig, "forecast_growth")
    horizon = _g(fig, "forecast_horizon") or 12
    fc = None
    if forecasts and metric:
        fc = forecasts.get(metric) if isinstance(forecasts, dict) else None
    grain = _g(fc, "grain") or "month"
    label = _g(fc, "quality_label")
    return growth, horizon, grain, label


def _top_risk(risks, metric):
    cand = [r for r in (risks or []) if not metric or _g(r, "metric") in (metric, None)]
    cand = cand or list(risks or [])
    if not cand:
        return None
    return sorted(cand, key=lambda r: -float(_g(r, "severity", 0.0) or 0.0))[0]


def cost_of_inaction(*, metric: str, rc=None, figures=None, forecasts=None,
                     risks=None) -> InactionRisk:
    """Build the InactionRisk for the headline metric (37.5)."""
    growth, horizon, grain, label = _forecast_growth(metric, figures, forecasts)
    risk = _top_risk(risks, metric)
    risk_support = _g(risk, "impact") or _g(risk, "title") or ""

    stasis = getattr(rc, "stasis", None)
    is_stasis = bool(stasis and getattr(stasis, "is_stasis", False))

    fc_clause = ""
    if growth is not None:
        fc_clause = (f"{metric} is projected to {'grow' if growth >= 0 else 'decline'} "
                     f"{abs(growth):.0f}% over the next {horizon} {grain}s"
                     + (f" ({label} confidence)" if label else "") + ".")

    if is_stasis:
        erosion = ("Continued stagnation — no growth engine emerges and the flat trajectory "
                   "persists, compounding the opportunity cost each period.")
        severity = "high" if getattr(stasis, "periods", 0) >= 6 else "moderate"
        summary = ("If no action is taken, the business remains flat: stagnation continues and "
                   "the absent growth engine stays absent.")
        # Stasis is authoritative (Phase 36): a flat business must NOT also carry a
        # high-confidence "decline X%" forecast clause — that contradicts the verdict. Use the
        # flat headline as the forward statement instead of the noisy extrapolation.
        fc_clause = getattr(stasis, "headline", "") or ""
    elif growth is not None and growth < 0:
        erosion = f"{metric} is projected to decline {abs(growth):.0f}% over the next {horizon} {grain}s."
        severity = "critical" if abs(growth) >= 15 else ("high" if abs(growth) >= 6 else "moderate")
        summary = f"If no action is taken, {erosion[:1].lower() + erosion[1:]}"
    elif risk is not None:
        erosion = risk_support or f"The identified {metric} risk is left to compound."
        sev_num = float(_g(risk, "severity", 0.5) or 0.5)
        severity = "high" if sev_num >= 0.66 else ("moderate" if sev_num >= 0.4 else "low")
        summary = f"If no action is taken, {erosion[:1].lower() + erosion[1:]}"
    else:
        erosion = (f"Limited near-term erosion expected; the main cost of inaction is the "
                   f"opportunity cost of not pursuing available {metric} upside.")
        severity = "low"
        summary = ("If no action is taken, performance likely holds in the near term — the cost "
                   "is forgone upside rather than decline.")

    return InactionRisk(
        metric=metric, expected_erosion=erosion, forecast_support=fc_clause,
        risk_support=risk_support, severity=severity, summary=summary)


def _g(obj, name, default=None):
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)
