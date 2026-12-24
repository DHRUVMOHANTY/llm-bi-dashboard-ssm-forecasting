"""
Phase 29B.2 — the Risk Engine.

Answers "what could go wrong?" with evidence, never boilerplate. Every risk is derived from
already-computed intelligence (the Figure Registry, the Driver Engine, the Forecast +
ForecastConfidence, the metric ranking, the polarity verdict) — the engine performs NO new I/O
and invents NO concern that the data does not show.

Discipline (enforced by construction):
  - No risk without evidence. Each detector requires a concrete observed signal.
  - No fabricated risks. A flat / stable / positive business with no adverse evidence → [].
  - Materiality gate. A risk is emitted only when severity × confidence clears a threshold;
    weak signals are dropped. "No material risks identified" is a valid, preferred answer.

The six observable risk archetypes:
  concentration  growth concentrated in one dimension value (region/customer/product/segment)
  forecast       the forward outlook leans on a single concentrated driver
  deceleration   realised growth materially exceeds projected growth (momentum fading)
  dependency     the change is driven almost entirely by one factor (volume OR rate)
  volatility     large instability across periods (the forecast is built on a shaky base)
  confidence     weak evidence — sparse history / an unreliable forecast
"""
from __future__ import annotations

from .models import Risk

# ── Thresholds (deterministic, documented) ──────────────────────────────────────
_MIN_SCORE = 0.18           # severity × confidence below this is not material → dropped
_SOFT_MIN_SCORE = 0.30      # momentum/quality risks must clear a higher bar on a positive deck
_CONC_PCT = 60.0            # a single dimension value at this share of the change = concentration
_DEP_PCT = 75.0            # a single PVM factor at this share = mono-causal dependency
_DECEL_HIST = 8.0           # realised YoY growth must be materially positive to decelerate
_DECEL_GAP = 8.0            # forecast must trail realised growth by this many points
_FCAST_POS = 5.0            # forecast must project this much growth to be "material"
_VOL_CV = 0.35              # coefficient of variation above this = volatile history
_VOL_QUALITY = 0.55         # ...and only when forecast quality is below this (else it's predictable)
_CONF_QUALITY = 0.45        # forecast quality below this (or sparse history) = weak evidence
_SPARSE_HISTORY = 6         # fewer history points than this = sparse


# ── Public API ───────────────────────────────────────────────────────────────────

def build_risks(*, figures=None, drivers=None, forecasts=None, ranking=None,
                polarity=None, lead_metric=None, adapter=None) -> list[Risk]:
    """Derive evidence-backed risks for the lead strategic metric.

    All inputs are already-assembled intelligence (no I/O). Returns [] when the evidence does
    not support a material risk — a flat/stable/positive business is honestly risk-free here.

    ``adapter`` — an optional Phase 54B Narrative Adapter (feature-flagged; default ``None``,
    Phase 65A). When supplied and available, each emitted risk is additively enriched (one
    authored business-meaning clause appended to ``impact``, plus a read-only
    ``business_context`` block) via the SAME Phase 55 narrative-enrichment machinery Decision
    Intelligence already uses — it changes no severity, confidence, score, type or evidence.
    Omitted/disabled → risks are byte-identical to the pre-65A output.
    """
    drivers = drivers or []
    forecasts = forecasts or {}
    metric = lead_metric or _lead_metric(figures, drivers, ranking)
    if not metric:
        return []

    figure = figures.get(metric) if figures is not None else None
    forecast = forecasts.get(metric)
    mdrivers = [d for d in drivers if getattr(d, "metric", None) == metric]
    positive_deck = _positive_dominant(polarity)

    risks: list[Risk] = []
    # Structural risks (concentration / forecast / dependency) hold even on a positive deck —
    # a thriving business CAN be over-concentrated. Soft risks (momentum / quality) clear a
    # higher bar when the verdict is strongly positive, so we never cry wolf on a winner.
    structural = [
        _concentration_or_forecast_risk(metric, mdrivers, figure, forecast),
        _dependency_risk(metric, mdrivers, figure, forecast),
    ]
    soft = [
        _deceleration_risk(metric, figure, forecast),
        _volatility_risk(metric, forecast),
        _confidence_risk(metric, forecast),
    ]
    for r in structural:
        if r is not None and r.score >= _MIN_SCORE:
            risks.append(r)
    soft_bar = _SOFT_MIN_SCORE if positive_deck else _MIN_SCORE
    for r in soft:
        if r is not None and r.score >= soft_bar:
            risks.append(r)

    risks = _dedup(risks)
    risks.sort(key=lambda r: (-r.score, r.type))
    for r in risks:
        _enrich(r, adapter)
    return risks


def risks_from_bundle(bundle, *, ranking=None, polarity=None, adapter=None) -> list[Risk]:
    """Convenience: read the Figure Registry, drivers and forecasts straight off an
    AnalyticsBundle. Used by the intelligence layer; no new computation."""
    if bundle is None:
        return []
    return build_risks(
        figures=getattr(bundle, "figures", None),
        drivers=getattr(bundle, "drivers", None) or [],
        forecasts=getattr(bundle, "forecasts", None) or {},
        ranking=ranking, polarity=polarity, adapter=adapter,
    )


def _enrich(risk: Risk, adapter) -> None:
    """Phase 65A: additive business-context enrichment (in place). Guard against import cycle
    (narrative_enrichment has no dependency on risk_engine, but the import stays lazy/defensive
    to match the established Decision Intelligence pattern) and never let an enrichment hiccup
    sink risk derivation."""
    if adapter is None or not getattr(adapter, "is_available", False):
        return
    try:
        from narrative_enrichment import enrich_risk
        enrich_risk(risk, adapter, metric=risk.metric)
    except Exception:
        pass


# ── Detectors (pure) ─────────────────────────────────────────────────────────────

def _concentration_or_forecast_risk(metric, drivers, figure, forecast) -> Risk | None:
    """Realised growth concentrated in one dimension value. When the forecast also projects
    material growth, the risk is forward-looking (the outlook leans on that concentration) and
    is typed `forecast`; otherwise it is typed `concentration`."""
    conc = next((d for d in drivers if d.driver_type == "concentration"), None)
    if conc is None:
        return None
    pct = abs(conc.contribution_pct or 0)
    if pct < _CONC_PCT:
        return None
    direction = "growth" if conc.direction == "positive" else "decline"
    dim = (conc.dimension or "segment")
    value = conc.dimension_value
    severity = min(0.95, 0.35 + (pct - 50.0) / 100.0)      # 60→0.45, 80→0.65, 100→0.85
    confidence = float(conc.confidence or 0.6)
    tf = _timeframe(forecast)
    evidence = [conc.explanation,
                f"{value} contributed {pct:.0f}% of {metric} {direction} {conc.period or 'YoY'}."]

    fc_growth = getattr(figure, "forecast_growth", None)
    if direction == "growth" and fc_growth is not None and fc_growth >= _FCAST_POS:
        # Forward-looking framing — the projection itself rests on this one driver.
        confidence = min(confidence, float(getattr(forecast, "confidence", confidence) or confidence))
        severity = min(0.95, severity + 0.05)
        evidence.append(f"The projected {fc_growth:.0f}% {metric} growth assumes {value} keeps contributing.")
        return _mk(
            title=f"{metric} outlook depends on {value}",
            rtype="forecast", severity=severity, confidence=confidence,
            evidence=evidence,
            impact=(f"The projected {fc_growth:.0f}% {metric} growth rests on continued strength in "
                    f"{value}. A slowdown there would materially reduce projected {metric} {tf}."),
            mitigation=(f"Broaden {metric} growth beyond {value} so the forecast does not depend on a "
                        f"single {dim.lower()}."),
            timeframe=tf, metric=metric, driver_ref=value,
        )
    return _mk(
        title=f"{metric} {direction} concentrated in {value}",
        rtype="concentration", severity=severity, confidence=confidence,
        evidence=evidence,
        impact=(f"A slowdown in {value} would materially reduce {metric} {tf}, since it accounts "
                f"for {pct:.0f}% of the {direction}."),
        mitigation=f"Diversify {metric} beyond {value} to reduce single-{dim.lower()} dependence.",
        timeframe=tf, metric=metric, driver_ref=value,
    )


def _dependency_risk(metric, drivers, figure, forecast) -> Risk | None:
    """The change is driven almost entirely by ONE factor — a single price/volume effect."""
    pvm = next((d for d in drivers if d.driver_type in ("volume", "rate")), None)
    if pvm is None:
        return None
    pct = abs(pvm.contribution_pct or 0)
    if pct < _DEP_PCT:
        return None
    factor = "volume" if pvm.driver_type == "volume" else "rate (price per unit)"
    other = "pricing" if pvm.driver_type == "volume" else "volume"
    direction = "growth" if pvm.direction == "positive" else "movement"
    severity = min(0.92, 0.3 + pct / 200.0)
    confidence = float(pvm.confidence or 0.6)
    tf = _timeframe(forecast)
    return _mk(
        title=f"{metric} change depends almost entirely on {pvm.driver_type}",
        rtype="dependency", severity=severity, confidence=confidence,
        evidence=[pvm.explanation, f"{factor} accounts for {pct:.0f}% of the {metric} change."],
        impact=(f"{metric} {direction} relies on {factor}; a reversal in {factor} would directly "
                f"erode {metric} {tf} with no second lever to absorb it."),
        mitigation=f"Develop {other} as a second growth lever to balance {metric} drivers.",
        timeframe=tf, metric=metric, driver_ref=pvm.driver_type,
    )


def _deceleration_risk(metric, figure, forecast) -> Risk | None:
    """Realised growth materially exceeds projected growth — momentum is fading."""
    if figure is None:
        return None
    hist, fc = getattr(figure, "delta_pct", None), getattr(figure, "forecast_growth", None)
    if hist is None or fc is None or hist < _DECEL_HIST:
        return None
    gap = hist - fc
    if gap < _DECEL_GAP:
        return None
    severity = min(0.9, 0.3 + gap / 100.0)
    confidence = float(getattr(forecast, "confidence", 0.5) or 0.5)   # only as sure as the forecast
    tf = _timeframe(forecast)
    return _mk(
        title=f"{metric} growth is decelerating",
        rtype="deceleration", severity=severity, confidence=confidence,
        evidence=[f"{metric} grew {hist:.0f}% {getattr(figure, 'period', 'YoY')} but is projected to "
                  f"grow only {fc:.0f}%.",
                  f"That is a {gap:.0f}-point slowdown in momentum."],
        impact=(f"Momentum is fading: the {gap:.0f}-point gap between realised and projected {metric} "
                f"growth signals the current trajectory is cooling {tf}."),
        mitigation=(f"Investigate what powered the realised {metric} growth and whether those drivers "
                    f"are repeatable, before momentum erodes further."),
        timeframe=tf, metric=metric,
    )


def _volatility_risk(metric, forecast) -> Risk | None:
    """Large instability across periods makes any forward projection fragile."""
    hist = list(getattr(forecast, "historical", []) or [])
    quality = float(getattr(forecast, "forecast_quality", getattr(forecast, "confidence", 1.0)) or 1.0)
    if len(hist) < 3 or quality >= _VOL_QUALITY:
        return None
    cv = _cv(hist)
    if cv < _VOL_CV:
        return None
    severity = min(0.85, 0.3 + cv / 2.0)
    confidence = round(min(0.8, 0.45 + len(hist) / 40.0), 2)   # more history → surer it's volatile
    tf = _timeframe(forecast)
    return _mk(
        title=f"{metric} is volatile across periods",
        rtype="volatility", severity=severity, confidence=confidence,
        evidence=[f"{metric} varies {cv * 100:.0f}% period-to-period (coefficient of variation).",
                  f"Forecast reliability is {getattr(forecast, 'quality_label', 'low')} as a result."],
        impact=(f"High period-to-period variation makes the {metric} projection fragile — actuals could "
                f"diverge sharply from plan {tf}."),
        mitigation=f"Treat the {metric} forecast as a range, not a point, and revisit it frequently.",
        timeframe=tf, metric=metric,
    )


def _confidence_risk(metric, forecast) -> Risk | None:
    """Weak evidence: an unreliable forecast or too little history to project from."""
    if forecast is None:
        return None
    quality = float(getattr(forecast, "forecast_quality", getattr(forecast, "confidence", 1.0)) or 1.0)
    points = int(getattr(forecast, "history_points", 0) or 0)
    label = getattr(forecast, "quality_label", "low")
    sparse = 0 < points < _SPARSE_HISTORY
    weak = quality < _CONF_QUALITY or label == "low"
    if not (sparse or weak):
        return None
    severity = min(0.8, 0.35 + (1.0 - quality) / 2.0)
    confidence = 0.7 if (sparse and weak) else 0.6      # we are confident the EVIDENCE is thin
    tf = _timeframe(forecast)
    evidence = [f"Forecast confidence for {metric} is {label} ({quality:.2f})."]
    if sparse:
        evidence.append(f"Only {points} periods of history are available to project from.")
    return _mk(
        title=f"{metric} outlook rests on weak evidence",
        rtype="confidence", severity=severity, confidence=confidence,
        evidence=evidence,
        impact=(f"Decisions anchored to the {metric} forecast carry elevated risk — the projection is "
                f"not well-supported by the available history."),
        mitigation=(f"Gather more {metric} history (or a leading indicator) before committing to targets "
                    f"built on this forecast."),
        timeframe=tf, metric=metric,
    )


# ── Helpers ──────────────────────────────────────────────────────────────────────

def _mk(*, title, rtype, severity, confidence, evidence, impact, mitigation, timeframe,
        metric, driver_ref=None) -> Risk:
    severity = round(float(severity), 3)
    confidence = round(float(confidence), 3)
    return Risk(
        title=title, type=rtype, severity=severity, severity_label=_sev_label(severity),
        confidence=confidence, score=round(severity * confidence, 3),
        evidence=[e for e in evidence if e], impact=impact, mitigation=mitigation,
        timeframe=timeframe, metric=metric, driver_ref=driver_ref,
    )


def _sev_label(s: float) -> str:
    return "high" if s >= 0.66 else ("moderate" if s >= 0.4 else "low")


def _timeframe(forecast) -> str:
    h = getattr(forecast, "horizon", None) if forecast is not None else None
    grain = getattr(forecast, "grain", "month") if forecast is not None else "month"
    if h:
        return f"over the next {h} {grain}s"
    return "over the next 12 months"


def _cv(values: list[float]) -> float:
    n = len(values)
    if n < 2:
        return 0.0
    mean = sum(values) / n
    if mean == 0:
        return 0.0
    var = sum((x - mean) ** 2 for x in values) / n
    return (var ** 0.5) / abs(mean)


def _positive_dominant(polarity) -> bool:
    pol = getattr(getattr(polarity, "polarity", None), "value", None)
    pos = float(getattr(polarity, "positive_weight", 0.0) or 0.0)
    neg = float(getattr(polarity, "negative_weight", 0.0) or 0.0)
    return pol == "positive" and pos > 0 and neg <= pos * 0.5


def _lead_metric(figures, drivers, ranking) -> str | None:
    if figures is not None and getattr(figures, "lead_forecast_metric", None):
        return figures.lead_forecast_metric
    for d in drivers or []:
        if getattr(d, "metric", None):
            return d.metric
    if ranking is not None:
        strat = sorted((p for p in ranking.profiles if p.tier == 1),
                       key=lambda p: (-p.importance_score, p.name))
        if strat:
            return strat[0].name
    return None


def _dedup(risks: list[Risk]) -> list[Risk]:
    """Keep the highest-scoring risk per (type, driver_ref) fingerprint."""
    best: dict[tuple, Risk] = {}
    for r in risks:
        key = (r.type, r.driver_ref)
        if key not in best or r.score > best[key].score:
            best[key] = r
    return list(best.values())
