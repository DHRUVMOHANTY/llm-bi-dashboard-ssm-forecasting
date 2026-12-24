"""
Forecast confidence — the single source of truth for the Forecast & Outlook section
(Phase 22.5, slice 5).

A forecast is only worth showing an executive if it's reliable. This module turns a raw
Mamba SSM projection (from the existing `connector_forecasting` engine — we never build a
second forecasting path) into one `ForecastConfidence` record that drives the forecast
KPI, chart, confidence band, projected-growth number, and the narrative — all consistent
because they read the same object.

`forecast_quality` (0–1) blends four reliability signals — history length, data density,
volatility, and the model's own confidence band width — so a short, noisy series is never
dressed up as a high-confidence prediction. Below the render threshold the forecast is
hidden, not downgraded silently. Connector-agnostic: it operates on the projected series,
not on any source specifics.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

# Quality bands.
_RENDER_THRESHOLD = 0.40        # below this the forecast is hidden, never shown as confident
_HIGH, _MODERATE = 0.62, 0.42
_FULL_HISTORY = 18.0            # points of history at/after which length stops helping


class ForecastConfidence(BaseModel):
    """One measure's forecast + its reliability — shared by every forecast widget."""
    measure: str
    horizon: int
    grain: str = "month"
    projected_value: float | None = None
    projected_growth_pct: float | None = None
    confidence: float = 0.0             # 0–1 (== forecast_quality; the headline confidence)
    interval_low: float | None = None
    interval_high: float | None = None
    forecast_quality: float = 0.0       # 0–1 reliability
    quality_label: str = "low"          # high | moderate | low
    history_points: int = 0
    model: str = "unavailable"
    renderable: bool = False            # quality ≥ threshold
    reason: str = ""
    # series carried for the chart (so KPI, chart, narrative all agree)
    historical: list[float] = Field(default_factory=list)
    forecast: list[float] = Field(default_factory=list)
    lower: list[float] = Field(default_factory=list)
    upper: list[float] = Field(default_factory=list)
    labels: list[str] = Field(default_factory=list)        # history + future labels

    def narrative(self) -> str:
        return forecast_narrative(self)

    @property
    def forecast_type(self) -> str:
        return classify_forecast_type(self)

    def why(self) -> dict:
        return forecast_why(self)


def score_forecast_quality(historical, forecast, lower, upper) -> float:
    """0–1 reliability from history length, density, volatility, and band tightness."""
    n = len(historical)
    if n < 4 or not forecast:
        return 0.0
    hist_score = min(n / _FULL_HISTORY, 1.0)
    density = 1.0 if n >= 6 else n / 6.0
    mean = sum(historical) / n
    if mean == 0:
        vol_score = 0.0
    else:
        var = sum((x - mean) ** 2 for x in historical) / n
        cv = (var ** 0.5) / abs(mean)
        vol_score = max(0.0, 1.0 - min(cv, 1.0))
    if forecast and lower and upper:
        proj = abs(forecast[-1]) + 1e-9
        width = abs(upper[-1] - lower[-1])
        band_score = max(0.0, 1.0 - min(width / proj, 1.0))
    else:
        band_score = 0.4
    return round(0.35 * hist_score + 0.15 * density + 0.25 * vol_score + 0.25 * band_score, 3)


def _label(quality: float) -> str:
    if quality >= _HIGH:
        return "high"
    if quality >= _MODERATE:
        return "moderate"
    return "low"


def build_forecast_confidence(measure, grain, horizon, series) -> ForecastConfidence:
    """Build a ForecastConfidence from a `connector_forecasting.ForecastSeries`."""
    hist = list(getattr(series, "historical", []) or [])
    fc = list(getattr(series, "forecast", []) or [])
    lo = list(getattr(series, "lower", []) or [])
    up = list(getattr(series, "upper", []) or [])
    hist_labels = list(getattr(series, "history_labels", []) or [])
    fut_labels = list(getattr(series, "forecast_labels", []) or [])
    model = getattr(series, "model", "unavailable")
    note = getattr(series, "note", None)

    if not fc:
        return ForecastConfidence(
            measure=measure, horizon=horizon, grain=grain, history_points=len(hist),
            model=model, renderable=False,
            reason=note or "no forecast produced (series too short or service unavailable)",
            historical=hist, labels=hist_labels)

    quality = score_forecast_quality(hist, fc, lo, up)
    label = _label(quality)
    last = hist[-1] if hist else 0.0
    proj = fc[-1]
    growth = ((proj - last) / abs(last) * 100.0) if last else None
    renderable = quality >= _RENDER_THRESHOLD
    reason = (f"{len(hist)} periods of history, {label} reliability"
              if renderable else
              f"{len(hist)} periods of history — quality {quality:.2f} below threshold, hidden")
    return ForecastConfidence(
        measure=measure, horizon=horizon, grain=grain,
        projected_value=round(proj, 2),
        projected_growth_pct=round(growth, 2) if growth is not None else None,
        confidence=quality, interval_low=round(lo[-1], 2) if lo else None,
        interval_high=round(up[-1], 2) if up else None,
        forecast_quality=quality, quality_label=label, history_points=len(hist),
        model=model, renderable=renderable, reason=reason,
        historical=hist, forecast=fc, lower=lo, upper=up,
        labels=[*hist_labels, *fut_labels])


def forecast_narrative(fc: ForecastConfidence) -> str:
    """An executive sentence + an honest confidence caveat, both from the same object."""
    if fc.projected_growth_pct is not None:
        direction = "grow" if fc.projected_growth_pct >= 0 else "decline"
        head = (f"{fc.measure} is projected to {direction} "
                f"{abs(fc.projected_growth_pct):.1f}% over the next {fc.horizon} {fc.grain}s.")
    else:
        head = f"{fc.measure} forecast generated over the next {fc.horizon} {fc.grain}s."
    caveat = {
        "high": "Forecast confidence is high.",
        "moderate": "Forecast confidence is moderate due to limited history.",
        "low": "Forecast confidence is low — treat this as indicative only.",
    }[fc.quality_label]
    # v1.2 Task 3 — a large move (>25%) presented without driver-level evidence is exploratory,
    # not strategic; say so rather than let the number alone imply a committed plan.
    if classify_forecast_type(fc) == "exploratory":
        caveat += " This is an exploratory projection, not a strategic commitment — treat the magnitude as indicative until driver-level evidence supports it."
    return f"{head} {caveat}"


_LARGE_MOVE_PCT = 25.0


def classify_forecast_type(fc: ForecastConfidence) -> str:
    """v1.2 Task 3 — Strategic vs Exploratory. Low-reliability forecasts, and forecasts that
    assert a large move (>25%) without high reliability to back it, are Exploratory: a scenario
    to watch, not a plan to commit capital against. Deterministic, from signals ``ForecastConfidence``
    already computes — no new forecasting logic."""
    if fc.quality_label == "low":
        return "exploratory"
    if fc.projected_growth_pct is not None and abs(fc.projected_growth_pct) > _LARGE_MOVE_PCT \
            and fc.quality_label != "high":
        return "exploratory"
    return "strategic"


def forecast_why(fc: ForecastConfidence) -> dict:
    """v1.2 Task 3 — every forecast answers 'why': the historical pattern behind it, its
    confidence interval, and — for a large or low-confidence move — what evidence is missing."""
    forecast_type = classify_forecast_type(fc)
    large_move = fc.projected_growth_pct is not None and abs(fc.projected_growth_pct) > _LARGE_MOVE_PCT
    primary_pattern = ("insufficient history to establish a pattern" if fc.history_points < 4 else
                        "trend continuation from the historical series")
    missing: list[str] = []
    if forecast_type == "exploratory":
        if fc.quality_label == "low":
            missing.append(f"Only {fc.history_points} periods of history — too short for a "
                            f"reliable trend.")
        if large_move:
            missing.append(f"A {abs(fc.projected_growth_pct):.0f}% projected move has no attached "
                            f"driver-level explanation — treat the magnitude as indicative only.")
    return {
        "forecastType": forecast_type,
        "primaryPattern": primary_pattern,
        "trend": f"{fc.history_points} periods of history, {fc.quality_label} reliability",
        "confidenceInterval": {"low": fc.interval_low, "high": fc.interval_high},
        "largeMove": large_move,
        "alternativeScenarios": (
            f"Range: {fc.interval_low} to {fc.interval_high} at the model's confidence band."
            if (fc.interval_low is not None and fc.interval_high is not None) else
            "No confidence band available to bound alternative scenarios."),
        "missingEvidence": missing,
    }
