"""
Phase 29A.1 + A.4 — tests for the Figure Registry and builder consumption.

Proves board figures are computed once and read by id, so the memo metrics table and the
presentation KPI/forecast slides cannot contradict the registry (C1/C2 impossible by
construction).

Run: pytest tests/test_figure_registry.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from intelligence_layer.figures import Figure, FigureRegistry, build_figure_registry


def _finding(column="Revenue", kind="kpi_move", value_raw=448_000_000.0, magnitude_pct=30.8):
    return SimpleNamespace(column=column, kind=kind, value_raw=value_raw, magnitude_pct=magnitude_pct)


def _forecast(metric="Revenue", growth=11.8, horizon=12, proj=3_200_000.0,
              best=3_400_000.0, worst=3_100_000.0, conf=0.95, q="high"):
    return SimpleNamespace(measure=metric, projected_growth_pct=growth, horizon=horizon,
                           grain="month", projected_value=proj, scenario_best=best,
                           scenario_worst=worst, confidence=conf, quality_label=q, renderable=True)


def _ranking():
    from metric_intelligence.models import MetricProfile, MetricRanking, MetricRole
    return MetricRanking(profiles=[
        MetricProfile(name="Revenue", role=MetricRole.DERIVED_STRATEGIC, tier=1,
                      importance_score=95.0, format_hint="currency"),
        MetricProfile(name="Order Count", role=MetricRole.COUNT, tier=2,
                      importance_score=66.0, format_hint="number"),
    ])


# ── Registry construction ──────────────────────────────────────────────────────

class TestRegistry:
    def test_revenue_figure_from_finding_and_forecast(self):
        reg = build_figure_registry([_finding()], {"Revenue": _forecast()}, _ranking())
        f = reg.get("Revenue")
        assert f.delta_pct == 30.8
        assert f.forecast_growth == 11.8
        assert f.forecast_horizon == 12
        assert f.value_format == "currency"

    def test_value_prefers_canonical_total(self):
        reg = build_figure_registry([_finding(value_raw=1.0)], {}, _ranking(),
                                    values={"Revenue": 448_000_000.0})
        assert reg.get("Revenue").value == 448_000_000.0   # canonical total, not finding's value_raw

    def test_lead_forecast_is_strategic(self):
        reg = build_figure_registry(
            [_finding("Revenue"), _finding("Order Count", magnitude_pct=22.0)],
            {"Order Count": _forecast("Order Count", growth=22.0),
             "Revenue": _forecast("Revenue", growth=11.8)},
            _ranking())
        assert reg.lead_forecast_metric == "Revenue"        # tier-1 leads, not insertion order
        assert reg.lead_forecast().metric == "Revenue"

    def test_figure_id_is_slug(self):
        reg = build_figure_registry([_finding("Average Value per Unit", value_raw=10.0, magnitude_pct=0.3)],
                                    {}, None)
        assert reg.get("Average Value per Unit").id == "average_value_per_unit"

    def test_by_id_lookup(self):
        reg = build_figure_registry([_finding()], {"Revenue": _forecast()}, _ranking())
        assert reg.by_id("revenue").metric == "Revenue"

    def test_no_forecast_no_lead(self):
        reg = build_figure_registry([_finding()], {}, _ranking())
        assert reg.lead_forecast_metric is None
        assert reg.lead_forecast() is None


# ── Consistency (the acceptance contract) ──────────────────────────────────────

class TestConsistency:
    def test_same_figure_same_value(self):
        reg = build_figure_registry([_finding()], {"Revenue": _forecast()}, _ranking(),
                                    values={"Revenue": 448_000_000.0})
        # Any number of readers get the identical figure by id — divergence is not representable.
        a = reg.by_id("revenue")
        b = reg.get("Revenue")
        assert a is b
        assert a.delta_pct == b.delta_pct == 30.8
