"""
Phase 32 S3 — Driver Durability Classifier.

Every major driver must be evaluated:

  Is this driver repeatable?

Classification:
  STRUCTURAL  — driven by durable business mechanisms (retention, expansion, pricing power)
  CYCLICAL    — repeats on a seasonal or economic cycle
  TEMPORARY   — promotion, one-time event, anomaly, or single-period spike
  UNKNOWN     — insufficient evidence to classify

Honest limitation: a single YoY snapshot cannot reliably distinguish STRUCTURAL from
TEMPORARY for many driver types. The classifier uses observable heuristics:
  - Seasonality signals from forecast data → CYCLICAL
  - Volume driver on a stable, non-volatile signal → STRUCTURAL proxy
  - Highly volatile historical series → TEMPORARY proxy
  - Rate driver (price effect) → UNKNOWN (could be strategic pricing or a promotion)
  - Concentration driver on a consistently dominant segment → STRUCTURAL proxy

When the evidence is ambiguous, this engine returns UNKNOWN rather than guessing.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Durability(str, Enum):
    STRUCTURAL = "structural"
    CYCLICAL   = "cyclical"
    TEMPORARY  = "temporary"
    UNKNOWN    = "unknown"


@dataclass
class DriverDurability:
    """Durability assessment for one driver."""
    metric: str
    driver_type: str
    durability: Durability
    rationale: str

    def to_dict(self) -> dict:
        return {
            "metric": self.metric,
            "driverType": self.driver_type,
            "durability": self.durability.value,
            "rationale": self.rationale,
        }


# ── Classification heuristics ─────────────────────────────────────────────────────

def classify_driver(driver, signal=None, forecast_result=None) -> DriverDurability:
    """
    Classify the durability of a single driver.

    Parameters
    ----------
    driver          : Driver object or dict from _driver_view
    signal          : BusinessSignal for the same metric (optional) — used for volatility
    forecast_result : ForecastResult for the same metric (optional) — used for seasonality
    """
    def g(attr):
        return driver.get(attr) if isinstance(driver, dict) else getattr(driver, attr, None)

    metric = g("metric") or "Unknown"
    driver_type = g("driver_type") or g("type") or "unknown"
    contribution_pct = float(g("contribution_pct") or g("contributionPct") or 50.0)
    volatility = getattr(signal, "volatility", None) if signal else None
    seasonality = getattr(signal, "seasonality", None) if signal else None

    # Check forecast seasonality proxy
    hist = list(getattr(forecast_result, "historical", []) or []) if forecast_result else []
    has_seasonality = _detect_seasonality(hist) or (seasonality is not None)

    dur, rationale = _classify(driver_type, contribution_pct, volatility, has_seasonality)
    return DriverDurability(metric=metric, driver_type=driver_type, durability=dur, rationale=rationale)


def classify_all_drivers(bundle, signals=None, forecasts=None) -> list[DriverDurability]:
    """Classify durability for every driver in the bundle."""
    drivers = list(getattr(bundle, "drivers", None) or [])
    sigs = {getattr(s, "metric", None): s for s in (signals or [])}
    fcs = dict(getattr(bundle, "forecasts", None) or {}) if forecasts is None else forecasts

    results = []
    for d in drivers:
        metric = _g(d, "metric")
        sig = sigs.get(metric)
        fr = fcs.get(metric) if isinstance(fcs, dict) else None
        results.append(classify_driver(d, signal=sig, forecast_result=fr))
    return results


# ── Core classifier ────────────────────────────────────────────────────────────────

def _classify(driver_type: str, contribution_pct: float, volatility: str | None,
              has_seasonality: bool) -> tuple[Durability, str]:
    """Return (Durability, rationale)."""

    if driver_type == "volume":
        if has_seasonality:
            return (Durability.CYCLICAL,
                    "Volume growth shows seasonal patterns, suggesting the driver repeats on a cycle "
                    "rather than reflecting permanent structural demand.")
        if volatility == "volatile":
            return (Durability.TEMPORARY,
                    "Volume growth is highly volatile period-to-period, suggesting this is not a "
                    "consistently repeatable driver. Further investigation is required.")
        if volatility == "stable":
            return (Durability.STRUCTURAL,
                    "Volume growth is consistent and stable, suggesting an underlying demand dynamic "
                    "that is repeatable — though a single year cannot confirm this definitively.")
        return (Durability.UNKNOWN,
                "Insufficient historical stability data to classify the volume driver as structural "
                "or temporary. Monitor over additional periods.")

    if driver_type == "rate":
        # Rate effects (price × volume decomposition) are the hardest to classify
        # without knowing if the price change was strategic or promotional
        return (Durability.UNKNOWN,
                "Rate-driven changes could reflect strategic pricing power (structural) or a "
                "promotional discount (temporary). The data alone cannot distinguish these — "
                "leadership context is required to classify this driver.")

    if driver_type == "concentration":
        if contribution_pct >= 75.0:
            if volatility == "stable":
                return (Durability.STRUCTURAL,
                        f"A single segment drives {contribution_pct:.0f}% of change with stable "
                        f"historical patterns, suggesting a consistently dominant driver — though "
                        f"this also represents a structural fragility if that segment weakens.")
            if volatility == "volatile":
                return (Durability.TEMPORARY,
                        f"Despite driving {contribution_pct:.0f}% of change, the historical series "
                        f"is volatile, suggesting the concentration may reflect a spike rather than "
                        f"a structural dynamic.")
        if has_seasonality:
            return (Durability.CYCLICAL,
                    "The dominant segment shows seasonal concentration patterns, suggesting the "
                    "driver is cyclical rather than structurally dominant year-round.")
        return (Durability.UNKNOWN,
                f"A single segment drives {contribution_pct:.0f}% of change, but a single-period "
                f"snapshot is insufficient to determine whether this is structural or temporary.")

    if driver_type in ("growth", "decline"):
        if has_seasonality:
            return (Durability.CYCLICAL,
                    "The directional trend shows seasonal patterns consistent with cyclical demand.")
        return (Durability.UNKNOWN,
                "Directional drivers (general growth/decline) require multi-period trend analysis "
                "to assess durability. The current evidence is insufficient.")

    return (Durability.UNKNOWN,
            f"Driver type '{driver_type}' does not have enough observable signals to classify "
            f"durability with confidence.")


def _detect_seasonality(historical: list[float]) -> bool:
    """
    Lightweight seasonality proxy: look for alternating high/low patterns in quarterly data.
    Returns True only when the signal is unambiguous.
    """
    if len(historical) < 8:
        return False
    mean = sum(historical) / len(historical)
    if mean == 0:
        return False
    # Check if even-indexed values consistently differ from odd-indexed values
    even = historical[::2]
    odd = historical[1::2]
    if not even or not odd:
        return False
    even_mean = sum(even) / len(even)
    odd_mean = sum(odd) / len(odd)
    relative_gap = abs(even_mean - odd_mean) / (abs(mean) or 1.0)
    return relative_gap >= 0.20   # ≥20% alternating swing = seasonal proxy


def _g(obj, attr):
    if isinstance(obj, dict):
        return obj.get(attr)
    return getattr(obj, attr, None)
