"""
Phase 30 — standardized forecast metadata.

ONE place that turns a ForecastResult into the canonical, display-ready forecast metadata every
surface must show. Kills the scattered "mamba" / "mamba_ssm" / "Mamba SSM" labels and the
T+7 / T+10 / forecastDays ambiguity — there is exactly one model label and one horizon expression.
"""
from __future__ import annotations

from pydantic import BaseModel

# Canonical, user-facing model label. The raw engine id ("mamba") is kept only for debugging.
MODEL_DISPLAY = "Mamba SSM"
# The confidence band the forecast draws (lower/upper are the 95% interval bounds).
INTERVAL_PCT = 95

_GRAIN_DAYS = {"day": 1, "week": 7, "month": 30, "quarter": 90, "year": 365}


class ForecastMeta(BaseModel):
    """The single, standardized forecast metadata block shown on every surface."""
    model: str = MODEL_DISPLAY          # always "Mamba SSM"
    model_id: str = "mamba"             # raw engine id (debug only)
    horizon_steps: int = 0
    grain: str = "month"
    horizon_days: int = 0               # steps × grain-days — the canonical horizon
    horizon_label: str = ""             # "360 Days"
    confidence: float = 0.0             # 0–1 forecast quality
    confidence_pct: int = 0             # round(confidence × 100)
    confidence_label: str = "low"       # high | moderate | low
    interval_pct: int = INTERVAL_PCT    # the CI band (95%)


def forecast_metadata(fr) -> ForecastMeta:
    """Standardize a ForecastResult's metadata. The horizon is always expressed in days
    (steps × grain) so no surface shows a raw step count or a T+N label."""
    steps = int(getattr(fr, "horizon", 0) or 0)
    grain = getattr(fr, "grain", "month") or "month"
    days = steps * _GRAIN_DAYS.get(grain, 30)
    conf = float(getattr(fr, "confidence", 0.0) or 0.0)
    return ForecastMeta(
        model=MODEL_DISPLAY,
        model_id=getattr(fr, "model", "mamba") or "mamba",
        horizon_steps=steps,
        grain=grain,
        horizon_days=days,
        horizon_label=f"{days} Days",
        confidence=round(conf, 3),
        confidence_pct=round(conf * 100),
        confidence_label=getattr(fr, "quality_label", "low") or "low",
        interval_pct=INTERVAL_PCT,
    )


def horizon_days_of(fr) -> int:
    """The canonical horizon in days for a ForecastResult (steps × grain-days)."""
    steps = int(getattr(fr, "horizon", 0) or 0)
    grain = getattr(fr, "grain", "month") or "month"
    return steps * _GRAIN_DAYS.get(grain, 30)
