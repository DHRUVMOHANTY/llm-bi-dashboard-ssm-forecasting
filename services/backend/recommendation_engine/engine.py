"""
Phase 29B.3 — the forecast-aware Recommendation Engine.

Answers "what should leadership do next?" with evidence, never templates. Every recommendation
is derived from already-computed intelligence (the Figure Registry, the Driver Engine, the Risk
Engine, the Forecast + ForecastConfidence) — NO new I/O, NO action invented from a raw metric.

Discipline (enforced by construction):
  - No recommendation without evidence. Each detector requires a driver, a risk, or a forecast
    signal. No evidence → no recommendation. [] is a valid answer.
  - Forecast-aware. Every recommendation names the outlook, its confidence, and the scenario
    implications — "invest in Region A" alone is rejected; "Region A drives 62% of growth and is
    projected to stay strongest over the next 12 months — invest while diversifying" is the bar.
  - No generic advice. "improve efficiency / focus on customers / monitor performance" are
    structurally impossible — only the five archetypes, each anchored to evidence.
  - Materiality. score = impact × confidence; below threshold → discarded. A flat business with
    no drivers and no risks → []. "No high-confidence strategic actions identified" is preferred.

The five recommendation archetypes:
  growth          strong positive driver + positive forecast → accelerate
  mitigation      a material risk (deceleration / forecast deterioration) → shore up
  diversification a concentration / dependency risk → broaden the base
  stabilization   a volatility / confidence risk → de-risk the forecast
  opportunity     positive forecast + an underexploited secondary driver → scale it
"""
from __future__ import annotations

from .models import Recommendation

# ── Thresholds (deterministic, documented) ──────────────────────────────────────
_MIN_SCORE = 0.18           # impact × confidence below this is not material → discarded
_STEADY_MIN_SCORE = 0.30    # on a flat/steady deck, only high-conviction actions survive
_FCAST_POS = 5.0            # forecast must project this much growth to be "positive/material"
_SECONDARY_LO = 12.0        # an underexploited driver contributes at least this much of the change
_SECONDARY_HI = 50.0        # ...but is not the dominant one (that's a concentration story instead)


# ── Public API ───────────────────────────────────────────────────────────────────

def build_recommendations(*, figures=None, drivers=None, risks=None, forecasts=None,
                          ranking=None, archetype=None, lead_metric=None,
                          adapter=None) -> list[Recommendation]:
    """Derive evidence-backed, forecast-aware recommendations for the lead strategic metric.

    All inputs are already-assembled intelligence (no I/O). Returns [] when nothing is supported
    by a driver, a risk, or a forecast signal — a flat business is honestly action-free here.

    ``adapter`` — an optional Phase 54B Narrative Adapter (feature-flagged; default ``None``,
    Phase 65A). When supplied and available, each emitted recommendation is additively enriched
    (one authored business-meaning clause appended to ``rationale``, plus a read-only
    ``business_context`` block) via the SAME Phase 55 narrative-enrichment machinery Decision
    Intelligence already uses — it changes no action, type, urgency, impact, confidence or score.
    Omitted/disabled → recommendations are byte-identical to the pre-65A output.
    """
    drivers = drivers or []
    risks = risks or []
    forecasts = forecasts or {}
    metric = lead_metric or _lead_metric(figures, drivers, risks, ranking)
    if not metric:
        return []

    figure = figures.get(metric) if figures is not None else None
    forecast = forecasts.get(metric)
    fc_clause = _forecast_clause(metric, figure, forecast)
    mdrivers = [d for d in drivers if getattr(d, "metric", None) == metric]
    mrisks = [r for r in risks if getattr(r, "metric", None) == metric]
    steady = (archetype or "") in ("steady_state", "", None)

    recs: list[Recommendation] = []
    recs += _growth_recs(metric, figure, forecast, fc_clause, mdrivers, mrisks, archetype)
    # Executive Quality Sprint 1, Work Item 2 — a risk-driven recommendation anchors to whichever
    # metric carries the MOST material matching risk, not the lead metric unconditionally. Every
    # archetype used to be forced onto ``metric`` even when the real evidence (a concentration,
    # deceleration or volatility risk) belonged to a DIFFERENT KPI, which is why recommendations
    # always repeated the same one or two metrics as the headline/drivers (Phase 71 F012, 32%).
    # When no risk outranks the lead metric's own (or none exists), behavior is unchanged — this
    # never forces diversity onto a genuinely single-metric deck.
    recs += _mitigation_recs(metric, figure, forecast, fc_clause, risks, figures, forecasts, archetype)
    recs += _diversification_recs(metric, fc_clause, drivers, risks, figures, forecasts, archetype)
    recs += _stabilization_recs(metric, forecast, fc_clause, risks, figures, forecasts, archetype)
    recs += _opportunity_recs(metric, figure, forecast, fc_clause, mdrivers, archetype)

    bar = _STEADY_MIN_SCORE if steady else _MIN_SCORE
    recs = [r for r in recs if r.score >= bar]
    recs = _dedup(recs)
    recs.sort(key=lambda r: (-_urgency_rank(r.urgency), -r.score, r.type))
    for r in recs:
        _enrich(r, adapter)
    return recs


def recommendations_from_bundle(bundle, *, ranking=None, adapter=None) -> list[Recommendation]:
    """Convenience: read figures, drivers, risks, forecasts and archetype off an AnalyticsBundle."""
    if bundle is None:
        return []
    return build_recommendations(
        figures=getattr(bundle, "figures", None),
        drivers=getattr(bundle, "drivers", None) or [],
        risks=getattr(bundle, "risks", None) or [],
        forecasts=getattr(bundle, "forecasts", None) or {},
        ranking=ranking, archetype=getattr(bundle, "archetype_id", None), adapter=adapter,
    )


def _enrich(rec: Recommendation, adapter) -> None:
    """Phase 65A: additive business-context enrichment (in place). Never let an enrichment
    hiccup sink recommendation derivation."""
    if adapter is None or not getattr(adapter, "is_available", False):
        return
    try:
        from narrative_enrichment import enrich_recommendation
        enrich_recommendation(rec, adapter, metric=rec.metric)
    except Exception:
        pass


# ── Detectors ────────────────────────────────────────────────────────────────────

def _growth_recs(metric, figure, forecast, fc_clause, drivers, risks, archetype) -> list[Recommendation]:
    """Strong positive driver + positive forecast → accelerate (with a diversification caveat
    when the same driver carries concentration risk)."""
    fc = getattr(figure, "forecast_growth", None) if figure else None
    if fc is None or fc < _FCAST_POS:
        return []
    top = _top_positive_driver(drivers)
    if top is None:
        return []
    pct = abs(top.contribution_pct or 0)
    value = top.dimension_value or "the leading driver"
    dim = (top.dimension or "driver").lower()
    conc_risk = next((r for r in risks if r.type in ("concentration", "forecast")), None)

    rationale = (f"{value} contributed {pct:.0f}% of {metric} growth and the outlook is positive — "
                 f"{fc_clause}")
    caveat = ""
    if conc_risk is not None:
        caveat = (f" Pair the investment with diversification so the {fc:.0f}% projection does not "
                  f"depend on {value} alone.")
    impact = min(0.9, 0.3 + fc / 50.0 + pct / 400.0)
    confidence = _blend(getattr(top, "confidence", 0.6), getattr(forecast, "confidence", 0.6))
    urgency = "high" if (fc >= 12 and (archetype or "") in ("growth_story", "opportunity")) else "moderate"
    return [_mk(
        title=f"Accelerate {metric} growth through {value}",
        rtype="growth", metric=metric,
        action=f"Increase investment in {value} to compound its contribution to {metric} growth." + caveat,
        rationale=rationale,
        expected_impact=_impact_clause(metric, forecast, up=True,
                                       fallback=f"Sustains the projected {fc:.0f}% {metric} growth."),
        urgency=urgency, impact=impact, confidence=confidence,
        drivers=[top.explanation], risks=[conc_risk.title] if conc_risk else [], forecasts=[fc_clause],
    )]


def _best_risk(risks, types):
    """The highest-severity risk of any of ``types``, regardless of which metric it belongs to —
    the evidence, not the lead metric, decides which KPI a risk-driven recommendation anchors to."""
    candidates = [r for r in risks if getattr(r, "type", None) in types]
    if not candidates:
        return None
    return max(candidates, key=lambda r: getattr(r, "severity", 0.0) or 0.0)


def _anchor_for(risk_metric, lead_metric, lead_figure, lead_forecast, lead_fc_clause, figures, forecasts):
    """The (metric, figure, forecast, forecast-clause) an anchored recommendation should cite —
    reuses the lead's already-computed values when the risk IS on the lead metric (no redundant
    lookup, and identical output to the pre-diversification behavior for a single-metric deck),
    else looks up that other metric's own figure/forecast (empty clause if it has none — never
    invents a forecast for a metric that isn't modeled)."""
    if not risk_metric or risk_metric == lead_metric:
        return lead_metric, lead_figure, lead_forecast, lead_fc_clause
    fig_m = figures.get(risk_metric) if figures is not None else None
    fc_m = (forecasts or {}).get(risk_metric)
    return risk_metric, fig_m, fc_m, _forecast_clause(risk_metric, fig_m, fc_m)


def _mitigation_recs(lead_metric, lead_figure, lead_forecast, lead_fc_clause, risks, figures,
                     forecasts, archetype) -> list[Recommendation]:
    """A material risk to the outlook (deceleration / forecast deterioration) → shore up momentum."""
    risk = _best_risk(risks, ("deceleration",))
    # A projected decline on the LEAD metric is itself a deterioration worth mitigating even
    # without an explicit decel risk (no other metric can substitute here — it's the lead's own
    # figure being read).
    fc = getattr(lead_figure, "forecast_growth", None) if lead_figure else None
    deteriorating = fc is not None and fc < 0
    if risk is None and not deteriorating:
        return []
    metric, figure, forecast, fc_clause = _anchor_for(
        getattr(risk, "metric", None) if risk else None, lead_metric, lead_figure, lead_forecast,
        lead_fc_clause, figures, forecasts)
    anchor = risk or _pseudo_risk_for_decline(metric, fc)
    impact = min(0.92, 0.35 + anchor.severity / 2.0)
    confidence = float(anchor.confidence or 0.6)
    urgency = "critical" if (archetype or "") in ("risk_alert", "turnaround") else "high"
    return [_mk(
        title=f"Mitigate fading {metric} momentum",
        rtype="mitigation", metric=metric,
        action=(f"Investigate what powered recent {metric} performance and reinforce the repeatable "
                f"drivers before the trajectory cools further."),
        rationale=f"{anchor.impact} {fc_clause}".strip(),
        expected_impact=_impact_clause(metric, forecast, up=True,
                                       fallback="Protects the base case against the worst-case path."),
        urgency=urgency, impact=impact, confidence=confidence,
        drivers=[], risks=[anchor.title], forecasts=[fc_clause],
    )]


def _diversification_recs(lead_metric, lead_fc_clause, drivers, risks, figures, forecasts,
                          archetype) -> list[Recommendation]:
    """A concentration / dependency risk → broaden the base so the outlook isn't single-threaded."""
    risk = _best_risk(risks, ("concentration", "dependency", "forecast"))
    if risk is None:
        return []
    metric, _figure, _forecast, fc_clause = _anchor_for(
        getattr(risk, "metric", None), lead_metric, None, None, lead_fc_clause, figures, forecasts)
    impact = min(0.9, 0.3 + risk.severity / 2.0)
    confidence = float(risk.confidence or 0.6)
    urgency = "high" if risk.severity_label == "high" else "moderate"
    anchor = risk.driver_ref or "the dominant driver"
    return [_mk(
        title=f"Diversify {metric} beyond {anchor}",
        rtype="diversification", metric=metric,
        action=f"Build secondary {metric} drivers so the outlook does not rest on {anchor}.",
        rationale=f"{risk.impact} {fc_clause}".strip(),
        expected_impact=(f"Reduces the exposure of projected {metric} performance to a single point "
                         f"of failure, narrowing downside risk."),
        urgency=urgency, impact=impact, confidence=confidence,
        drivers=[], risks=[risk.title], forecasts=[fc_clause],
    )]


def _stabilization_recs(lead_metric, lead_forecast, lead_fc_clause, risks, figures, forecasts,
                        archetype) -> list[Recommendation]:
    """A volatility / confidence risk → de-risk the forecast (treat it as a range, gather evidence)."""
    risk = _best_risk(risks, ("volatility", "confidence"))
    if risk is None:
        return []
    metric, _figure, forecast, fc_clause = _anchor_for(
        getattr(risk, "metric", None), lead_metric, None, lead_forecast, lead_fc_clause, figures,
        forecasts)
    impact = min(0.85, 0.25 + risk.severity / 2.0)
    confidence = float(risk.confidence or 0.6)
    de_risk = ("Gather more history (or a leading indicator) and plan against a range"
               if risk.type == "confidence"
               else "Plan against a range, not a point, and revisit the forecast frequently")
    return [_mk(
        title=f"Stabilize the {metric} outlook",
        rtype="stabilization", metric=metric,
        action=f"{de_risk} before committing targets to the {metric} forecast.",
        rationale=f"{risk.impact} {fc_clause}".strip(),
        expected_impact=(f"Narrows the gap between the best- and worst-case {metric} scenarios, making "
                         f"plans more robust to surprise."),
        urgency="moderate", impact=impact, confidence=confidence,
        drivers=[], risks=[risk.title], forecasts=[fc_clause],
    )]


def _opportunity_recs(metric, figure, forecast, fc_clause, drivers, archetype) -> list[Recommendation]:
    """Positive forecast + an underexploited secondary driver → scale the under-leveraged contributor."""
    fc = getattr(figure, "forecast_growth", None) if figure else None
    if fc is None or fc < _FCAST_POS:
        return []
    sec = _secondary_driver(drivers)
    if sec is None:
        return []
    pct = abs(sec.contribution_pct or 0)
    value = sec.dimension_value or "a secondary driver"
    impact = min(0.8, 0.25 + fc / 60.0 + pct / 200.0)
    confidence = _blend(getattr(sec, "confidence", 0.6), getattr(forecast, "confidence", 0.6))
    urgency = "moderate" if (archetype or "") in ("growth_story", "opportunity") else "low"
    return [_mk(
        title=f"Capture upside from {value}",
        rtype="opportunity", metric=metric,
        action=f"Scale up {value}, an underexploited {metric} contributor, while the outlook is favorable.",
        rationale=(f"{value} already contributes {pct:.0f}% of {metric} growth with room to expand, and "
                   f"{fc_clause}"),
        expected_impact=_impact_clause(metric, forecast, up=True,
                                       fallback=f"Adds headroom above the base-case {fc:.0f}% growth."),
        urgency=urgency, impact=impact, confidence=confidence,
        drivers=[sec.explanation], risks=[], forecasts=[fc_clause],
    )]


# ── Helpers ──────────────────────────────────────────────────────────────────────

def _mk(*, title, rtype, metric, action, rationale, expected_impact, urgency, impact, confidence,
        drivers, risks, forecasts) -> Recommendation:
    impact = round(min(1.0, max(0.0, float(impact))), 3)
    confidence = round(min(1.0, max(0.0, float(confidence))), 3)
    return Recommendation(
        title=title, type=rtype, metric=metric, action=action.strip(), rationale=rationale.strip(),
        expected_impact=expected_impact.strip(), urgency=urgency, impact=impact, confidence=confidence,
        score=round(impact * confidence, 3),
        supporting_drivers=[d for d in drivers if d], supporting_risks=[r for r in risks if r],
        supporting_forecasts=[f for f in forecasts if f],
    )


def _forecast_clause(metric, figure, forecast) -> str:
    """A compact forecast statement: outlook + confidence + scenario bounds."""
    fc = getattr(figure, "forecast_growth", None) if figure else None
    if fc is None:
        return ""
    h = getattr(figure, "forecast_horizon", None) if figure else None
    parts = [f"{metric} is projected to {'grow' if fc >= 0 else 'decline'} {abs(fc):.0f}% over the "
             f"next {h or 12} months"]
    label = getattr(forecast, "quality_label", None) if forecast else None
    if label:
        parts[0] += f" ({label} confidence)"
    best = getattr(forecast, "scenario_best", None) if forecast else None
    worst = getattr(forecast, "scenario_worst", None) if forecast else None
    if best is not None and worst is not None:
        parts.append(f"best case {best:,.0f}, worst case {worst:,.0f}")
    return "; ".join(parts) + "."


def _impact_clause(metric, forecast, *, up: bool, fallback: str) -> str:
    best = getattr(forecast, "scenario_best", None) if forecast else None
    worst = getattr(forecast, "scenario_worst", None) if forecast else None
    if best is not None and worst is not None:
        if up:
            return f"Moves {metric} toward the best case (~{best:,.0f}) and away from the worst (~{worst:,.0f})."
        return f"Protects {metric} from the worst case (~{worst:,.0f})."
    return fallback


def _top_positive_driver(drivers):
    positives = [d for d in drivers
                 if getattr(d, "direction", "") == "positive"
                 and getattr(d, "driver_type", "") in ("growth", "concentration")]
    if not positives:
        return None
    # concentration first (it IS the dominant contributor), else the largest growth contributor.
    conc = next((d for d in positives if d.driver_type == "concentration"), None)
    if conc is not None:
        return conc
    return max(positives, key=lambda d: abs(d.contribution_pct or 0))


def _secondary_driver(drivers):
    positives = sorted(
        (d for d in drivers if getattr(d, "direction", "") == "positive"
         and getattr(d, "driver_type", "") == "growth"),
        key=lambda d: -abs(d.contribution_pct or 0))
    for d in positives[1:]:           # skip the leading one — we want an UNDER-exploited driver
        pct = abs(d.contribution_pct or 0)
        if _SECONDARY_LO <= pct <= _SECONDARY_HI:
            return d
    return None


def _pseudo_risk_for_decline(metric, fc):
    """A lightweight risk-shaped object for a projected decline with no explicit deceleration risk."""
    from .models import Recommendation  # noqa: F401 (keep import-local symmetry)

    class _R:
        title = f"{metric} is projected to decline"
        impact = f"{metric} is projected to decline {abs(fc):.0f}% — momentum is deteriorating."
        severity = min(0.9, 0.4 + abs(fc) / 100.0)
        confidence = 0.6
    return _R()


def _blend(a, b) -> float:
    a = float(a or 0.6)
    b = float(b or 0.6)
    return round(0.5 * (a + b), 3)


def _urgency_rank(u: str) -> int:
    return {"critical": 3, "high": 2, "moderate": 1, "low": 0}.get(u, 1)


def _lead_metric(figures, drivers, risks, ranking) -> str | None:
    if figures is not None and getattr(figures, "lead_forecast_metric", None):
        return figures.lead_forecast_metric
    for seq in (drivers or [], risks or []):
        for x in seq:
            if getattr(x, "metric", None):
                return x.metric
    if ranking is not None:
        strat = sorted((p for p in ranking.profiles if p.tier == 1),
                       key=lambda p: (-p.importance_score, p.name))
        if strat:
            return strat[0].name
    return None


def _dedup(recs: list[Recommendation]) -> list[Recommendation]:
    """Keep the highest-scoring recommendation per (type, metric) fingerprint."""
    best: dict[tuple, Recommendation] = {}
    for r in recs:
        key = (r.type, r.metric)
        if key not in best or r.score > best[key].score:
            best[key] = r
    return list(best.values())
