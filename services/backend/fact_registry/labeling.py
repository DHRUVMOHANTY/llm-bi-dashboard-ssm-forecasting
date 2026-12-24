"""
Phase 34.4 — Context-aware labeling.

A number without a context label is how "-3.7% YoY", "-60% peak-to-trough", and
"-11% forecast" come to look like a contradiction. Every fact renders WITH its context.

  Revenue  $2.3K          Current FY2025 Revenue
  Revenue  -3.7%          YoY Change FY2024→FY2025
  Revenue  -10.7%         Forecast Change · Next 12 Months
  Revenue  $34/quarter    Forecast Horizon Value
  USA      22%            % of Total Revenue
  Volume   100%           % of the Change

Rules enforced by `context_label`:
  * never a percentage without a comparison label
  * never a forecast value without its grain
"""
from __future__ import annotations

from trust_layer.metric_context_registry import MetricContext

from .models import Fact

_CONTEXT_LABELS = {
    MetricContext.CURRENT: "Current",
    MetricContext.YOY: "YoY Change",
    MetricContext.QOQ: "QoQ Change",
    MetricContext.MOM: "MoM Change",
    MetricContext.FORECAST: "Forecast Horizon Value",
    MetricContext.FORECAST_DELTA: "Forecast Change",
    MetricContext.SEGMENT_SHARE: "% of Total",
    MetricContext.CONTRIBUTION: "% of the Change",
}


def context_label(fact: Fact) -> str:
    """A human label that names exactly what kind of number this is.

    Guarantees: a change/forecast/share number is never returned bare — it always
    carries its comparison and (for forecasts) its grain."""
    base = _CONTEXT_LABELS.get(fact.context, fact.context.value)
    tf = (fact.timeframe or "").replace("_", " ").strip()

    if fact.context in (MetricContext.YOY, MetricContext.QOQ, MetricContext.MOM):
        return f"{base} {tf}".strip() if tf else base
    if fact.context is MetricContext.FORECAST_DELTA:
        return f"{base} · {tf}".strip(" ·") if tf else base
    if fact.context is MetricContext.FORECAST:
        grain = fact.grain or "period"
        return f"{base} (per {grain})" if grain not in ("total", "") else base
    if fact.context in (MetricContext.SEGMENT_SHARE, MetricContext.CONTRIBUTION):
        return f"{base} {fact.metric}".strip()
    if fact.context is MetricContext.CURRENT:
        return f"{base} {tf} {fact.metric}".strip()
    return base


def format_value(fact: Fact) -> str:
    """Render the numeric portion with its unit — compact and grain-aware."""
    v = fact.value
    if fact.unit == "%":
        return f"{v:+.1f}%" if fact.is_change else f"{v:.0f}%"
    if fact.unit == "USD":
        sym = "$"
        if abs(v) >= 1_000_000:
            num = f"{sym}{v/1_000_000:.1f}M"
        elif abs(v) >= 1_000:
            num = f"{sym}{v/1_000:.1f}K"
        else:
            num = f"{sym}{v:,.2f}" if abs(v) < 100 else f"{sym}{v:,.0f}"
        if fact.context is MetricContext.FORECAST and fact.grain not in ("total", ""):
            num += f"/{fact.grain.replace('ly', '')}"
        return num
    if abs(v) >= 1_000:
        return f"{v:,.0f}"
    return f"{v:,.2f}".rstrip("0").rstrip(".")


def render(fact: Fact) -> str:
    """Full labeled rendering: '$2.3K — Current FY2025 Revenue'."""
    return f"{format_value(fact)} — {context_label(fact)}"
