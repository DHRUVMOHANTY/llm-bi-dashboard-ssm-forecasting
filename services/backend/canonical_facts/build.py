"""
Phase 40 — build the CanonicalFactStore.

The store is derived from the SAME canonical source the board figures use: the Figure Registry
(intelligence_layer.figures), which resolves one YoY per metric from the time-signal `kpi_move`
finding and excludes contribution shares. We reuse `build_figure_registry` verbatim — no new
computation, no second YoY — and adapt each Figure into a CanonicalFact with a derived direction.
"""
from __future__ import annotations

from .models import (CanonicalFact, CanonicalFactStore, INCOHERENT_PCT,
                     direction_of)


def from_figure_registry(registry) -> CanonicalFactStore:
    facts: dict[str, CanonicalFact] = {}
    for metric, fig in (getattr(registry, "figures", {}) or {}).items():
        yoy = getattr(fig, "delta_pct", None)
        warning = None
        if yoy is not None and abs(yoy) > INCOHERENT_PCT:
            # requirement #5 — keep the analytics defect VISIBLE, do not silently narrate it
            warning = (f"YoY magnitude {yoy:+.0f}% exceeds ±{INCOHERENT_PCT:.0f}% — likely a ratio "
                       f"denominator crossing zero; verify the base before reporting.")
        facts[metric] = CanonicalFact(
            metric=metric,
            value=getattr(fig, "value", None),
            yoy=yoy,
            direction=direction_of(yoy),
            magnitude_pct=yoy,
            confidence=getattr(fig, "confidence", None),
            value_format=getattr(fig, "value_format", "number"),
            forecast_growth=getattr(fig, "forecast_growth", None),
            analytics_warning=warning,
            source="figure_registry",
        )
    return CanonicalFactStore(facts=facts)


def build_canonical_store(findings=None, forecasts=None, ranking=None, values=None,
                          figure_registry=None) -> CanonicalFactStore:
    """Build the store. Prefer an already-built Figure Registry; otherwise build one from the
    same inputs (findings + forecasts + ranking) so the YoY is identical to the board figures."""
    if figure_registry is None:
        try:
            from intelligence_layer.figures import build_figure_registry
            figure_registry = build_figure_registry(
                findings or [], forecasts or {}, ranking=ranking, values=values)
        except Exception:
            return CanonicalFactStore()
    return from_figure_registry(figure_registry)
