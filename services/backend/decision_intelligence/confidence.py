"""
Phase 37.7 — Decision confidence (0–100).

A blend of the confidences the package already carries — forecast quality, entity attribution
(or stasis) confidence, risk certainty, opportunity quality — NOT a fabricated precision. When
evidence is thin the blend is capped at Low (37.7's "DO NOT fabricate precision").

The weighting leads with entity confidence because the canonical decision is driven by the
Phase 35 entity root cause; the forecast is the next strongest signal.
"""
from __future__ import annotations

from .models import DecisionConfidence

_W_ENTITY, _W_FORECAST, _W_RISK, _W_OPP = 0.35, 0.30, 0.20, 0.15


def _entity_conf(rc) -> tuple[float, str | None]:
    stasis = getattr(rc, "stasis", None)
    if stasis is not None and getattr(stasis, "is_stasis", False):
        return float(getattr(stasis, "confidence", 0.0)) * 100.0, "stasis verdict"
    chain = getattr(rc, "chain", None)
    if chain is not None and getattr(chain, "causes", None):
        return float(getattr(chain, "confidence", 0.0)) * 100.0, "concentrated entity cause"
    # below_noise / diffuse / offsetting → we are confident there is NO reliable cause, but that
    # is low confidence in a directional action.
    return 35.0, None


def _forecast_conf(metric, figures, forecasts) -> tuple[float, bool]:
    fc = None
    if forecasts and metric:
        fc = forecasts.get(metric) if isinstance(forecasts, dict) else None
    q = _g(fc, "confidence")
    if q is None and figures is not None and metric:
        getter = getattr(figures, "get", None)
        fig = figures.get(metric) if callable(getter) else None
        q = _g(fig, "forecast_confidence")
    if q is None:
        return 50.0, False
    return float(q) * (100.0 if q <= 1.0 else 1.0), True


def _risk_conf(risks, metric) -> float:
    cand = [r for r in (risks or []) if not metric or _g(r, "metric") in (metric, None)] or list(risks or [])
    if not cand:
        return 50.0
    top = max(cand, key=lambda r: float(_g(r, "confidence", 0.0) or 0.0))
    c = _g(top, "confidence")
    return float(c) * 100.0 if c is not None else 50.0


def _opp_quality(opportunities) -> tuple[float, bool]:
    if not opportunities:
        return 30.0, False
    confs = [float(getattr(o, "confidence", 0.0) or 0.0) for o in opportunities]
    return (sum(confs) / len(confs)) * 100.0, True


def _driver_reliability(drivers, metric: str) -> tuple[float, bool]:
    """v2.0 Task 13 — the driver engine's OWN confidence on this metric's actual drivers,
    previously never read by decision_confidence at all (ANALYTICS_ENGINE_AUDIT.md)."""
    cand = [d for d in (drivers or []) if not metric or getattr(d, "metric", None) == metric]
    if not cand:
        return 50.0, False
    confs = [float(getattr(d, "confidence", 0.0) or 0.0) for d in cand]
    return (sum(confs) / len(confs)) * 100.0, True


def _traceability(metric: str, adapter) -> tuple[float, bool]:
    """v2.0 Task 13 — does this metric trace to an authored EKL concept at all? A real proxy for
    "is this decision grounded in curated business knowledge or a bare statistical read" —
    previously absent from the score (only ever computed offline, in qa_engine, unconnected)."""
    if adapter is None or not getattr(adapter, "is_available", False):
        return 40.0, False   # no adapter available at all — neutral-low, not a fabricated number
    try:
        from business_plausibility.constraints import find_authored_kpi
        kpi = find_authored_kpi(metric, adapter)
    except Exception:
        kpi = None
    if kpi is not None:
        return 90.0, True
    return 25.0, False       # adapter available but THIS metric isn't authored — a real gap


def decision_confidence(*, metric: str, rc=None, figures=None, forecasts=None,
                        risks=None, opportunities=None, drivers=None, adapter=None) -> DecisionConfidence:
    entity, entity_note = _entity_conf(rc)
    forecast, has_forecast = _forecast_conf(metric, figures, forecasts)
    risk = _risk_conf(risks, metric)
    opp, has_opp = _opp_quality(opportunities)
    driver_rel, has_driver = _driver_reliability(drivers, metric)
    trace, is_traceable = _traceability(metric, adapter)

    # Diagnosis-anchored confidence (stable). Confidence in the DECISION is governed by confidence
    # in the DIAGNOSIS (the entity / stasis verdict), nudged only modestly by corroborating
    # forecast / risk / opportunity / driver-reliability / traceability signals. This is the
    # deliberate fix for the run-to-run instability where Mamba forecast-confidence variance alone
    # swung the label across a threshold (the observed 59-Moderate ↔ 81-High flapping). The
    # blended score is kept as a secondary signal but is capped at ¼ of the weight so it can no
    # longer drive the label.
    corroboration = 0.35 * forecast + 0.20 * risk + 0.15 * opp + 0.20 * driver_rel + 0.10 * trace
    score = 0.75 * entity + 0.25 * corroboration
    reasons: list[str] = []
    if entity_note:
        reasons.append(f"Strong evidence: {entity_note} ({entity:.0f}/100).")
    else:
        reasons.append("No statistically reliable entity-level cause — directional confidence is limited.")
    reasons.append(("Forecast confidence is " + ("available" if has_forecast else "moderate by default")
                    + f" ({forecast:.0f}/100), used only to corroborate."))
    if not has_opp:
        reasons.append("Limited opportunity sample — no material growth signal to corroborate the action.")
    if has_driver:
        reasons.append(f"Driver reliability from the driver engine's own confidence ({driver_rel:.0f}/100).")
    else:
        reasons.append("No driver-engine confidence available for this metric — driver reliability held neutral.")
    if is_traceable:
        reasons.append(f"Traceable to an authored EKL KPI ({trace:.0f}/100).")
    elif adapter is not None and getattr(adapter, "is_available", False):
        reasons.append("This metric is not authored in the resolved knowledge pack — traceability is limited.")

    # Honesty cap: with neither a reliable entity cause NOR a real forecast, never claim High.
    if entity_note is None and not has_forecast:
        score = min(score, 45.0)
        reasons.append("Evidence is thin; confidence capped — leadership judgement required.")

    score = max(0.0, min(100.0, score))
    # The LABEL is pinned to the diagnosis, not the forecast:
    #  • no reliable cause            → never above Moderate;
    #  • stasis (build a NEW engine)  → an unproven move is a Moderate call at best, never High;
    #  • a concentrated, evidenced cause can earn High when the anchored score supports it.
    if entity_note is None:
        label = "Moderate" if score >= 45 else "Low"
        reasons.append("Confidence label held at the diagnosis: no reliable cause caps it below High.")
    elif "stasis" in entity_note:
        label = "Moderate" if score >= 45 else "Low"
        reasons.append("Confidence label held at the diagnosis: the recommended new initiative is "
                       "an unproven move, so confidence is capped at Moderate.")
    else:
        label = "High" if score >= 70 else ("Moderate" if score >= 45 else "Low")
    return DecisionConfidence(
        score=score, label=label, forecast_confidence=forecast, entity_confidence=entity,
        risk_certainty=risk, opportunity_quality=opp, driver_reliability=driver_rel,
        traceability=trace, reasons=reasons)


def _g(obj, name, default=None):
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)
