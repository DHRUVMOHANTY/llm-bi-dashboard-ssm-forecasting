"""
Phase 31 S1 — Business Signal Engine.

Translate each strategic metric into business BEHAVIOR using ONLY values already in the bundle
(figure YoY delta, forecast growth, forecast history for volatility, forecast confidence). No new
analytics: this reads the Figure Registry + ForecastResult and describes how the metric behaves.
"""
from __future__ import annotations

from .models import BusinessSignal

_MATERIAL = 3.0        # |YoY %| above this is a real move (else flat)
_ACCEL_GAP = 5.0       # forecast vs realised gap that counts as accel/decel
_VOL_CV = 0.5          # coefficient of variation above this = volatile


def build_business_signals(bundle, ranking=None, *, max_signals: int = 6) -> list[BusinessSignal]:
    figures = getattr(bundle, "figures", None)
    if figures is None:
        return []
    forecasts = getattr(bundle, "forecasts", None) or {}
    metrics = _ordered_strategic_metrics(figures, ranking)

    out: list[BusinessSignal] = []
    for m in metrics[:max_signals]:
        fig = figures.get(m)
        if fig is None:
            continue
        sig = _signal_for(m, fig, forecasts.get(m))
        if sig is not None:
            out.append(sig)
    return out


def _signal_for(metric, fig, fr) -> BusinessSignal | None:
    delta = getattr(fig, "delta_pct", None)
    fc = getattr(fig, "forecast_growth", None)
    if delta is None and fc is None:
        return None

    trend, direction = _trend(delta)
    momentum, accel, decel = _momentum(delta, fc)
    vol_label = _volatility(fr)
    conf = _confidence(fig, fr)
    behavior = _behavior_sentence(metric, trend, momentum, fc, vol_label)
    return BusinessSignal(
        metric=metric, direction=direction, trend=trend, momentum=momentum,
        accelerating=accel, decelerating=decel, volatility=vol_label,
        forecast_growth=fc, confidence=conf, behavior=behavior, delta_pct=delta,
    )


def _trend(delta) -> tuple[str, str]:
    if delta is None:
        return "flat", "neutral"
    if delta >= _MATERIAL:
        return "rising", "positive"
    if delta <= -_MATERIAL:
        return "declining", "negative"
    return "flat", "neutral"


def _momentum(delta, fc):
    """Accelerating/slowing by comparing realised YoY to the forward projection."""
    if delta is None or fc is None:
        return "steady", False, False
    gap = fc - delta
    if gap >= _ACCEL_GAP:
        return "accelerating", True, False
    if gap <= -_ACCEL_GAP:
        return "slowing", False, True
    return "steady", False, False


def _volatility(fr) -> str | None:
    hist = list(getattr(fr, "historical", []) or []) if fr is not None else []
    if len(hist) < 3:
        return None
    mean = sum(hist) / len(hist)
    if mean == 0:
        return None
    var = sum((x - mean) ** 2 for x in hist) / len(hist)
    cv = (var ** 0.5) / abs(mean)
    return "volatile" if cv >= _VOL_CV else "stable"


def _confidence(fig, fr) -> float:
    c = getattr(fr, "confidence", None) if fr is not None else None
    if c is None:
        c = getattr(fig, "confidence", None)
    return round(float(c), 3) if isinstance(c, (int, float)) else 0.5


def _behavior_sentence(metric, trend, momentum, fc, vol_label) -> str:
    """A behavior description — never a raw value."""
    if trend == "rising":
        base = (f"{metric} growth remains positive but momentum is slowing"
                if momentum == "slowing"
                else f"{metric} growth is accelerating" if momentum == "accelerating"
                else f"{metric} is growing steadily")
    elif trend == "declining":
        base = (f"{metric} is contracting and the decline is deepening"
                if momentum == "slowing"  # "slowing" growth on a negative trend = worse
                else f"{metric} is contracting")
    else:
        base = f"{metric} is holding broadly flat"

    if fc is not None and abs(fc) >= _MATERIAL:
        if fc > 0:
            # A positive forecast on a falling/flat trend is a projected REBOUND, not "further growth".
            phrase = ("further growth" if trend == "rising"
                      else "a rebound" if trend == "declining" else "growth")
        else:
            phrase = "further decline" if trend == "declining" else "a downturn"
        base += f", though the forecast points to {phrase} of about {abs(fc):.0f}% ahead" \
                if (fc > 0) != (trend == "rising") and trend != "flat" \
                else f", with the forecast pointing to {phrase} of about {abs(fc):.0f}% ahead"
    if vol_label == "volatile":
        base += " — though period-to-period swings make the path uncertain"
    return base + "."


def _ordered_strategic_metrics(figures, ranking) -> list[str]:
    metrics = list(getattr(figures, "figures", {}).keys())
    if ranking is None:
        return metrics
    def key(m):
        prof = ranking.profile(m) if hasattr(ranking, "profile") else None
        tier = getattr(prof, "tier", 9) if prof else 9
        imp = getattr(prof, "importance_score", 0.0) if prof else 0.0
        return (tier, -imp, m)
    return sorted(metrics, key=key)
