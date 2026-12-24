"""
Phase 29A.5 + A.6 — growth-magnitude-aware archetype + timeframe labels.

A.5: a strategic metric growing materially YoY + forecast (negatives not dominant) cannot be
neutral/steady_state; strong negatives alongside → turnaround. Polarity guard preserved.
A.6: every rendered percentage carries a timeframe label.

Run: pytest tests/test_archetype_magnitude.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from intelligence_layer import _growth_magnitude_archetype
from intelligence_layer.figures import Figure, FigureRegistry


def _registry(hist=30.8, fc=11.8):
    return FigureRegistry(
        figures={"Revenue": Figure(id="revenue", metric="Revenue", value=4.5e8,
                                   value_format="currency", delta_pct=hist, forecast_growth=fc)},
        lead_forecast_metric="Revenue",
    )


def _ranking():
    from metric_intelligence.models import MetricProfile, MetricRanking, MetricRole
    return MetricRanking(profiles=[
        MetricProfile(name="Revenue", role=MetricRole.DERIVED_STRATEGIC, tier=1, importance_score=95.0),
        MetricProfile(name="Margin", role=MetricRole.RATIO, tier=2, importance_score=72.0),
    ])


def _pol(value="neutral"):
    return SimpleNamespace(polarity=SimpleNamespace(value=value))


def _neg_finding(column="Margin", mag=-20.0):
    return SimpleNamespace(column=column, severity="negative", magnitude_pct=mag)


# ── A.5 archetype cases ─────────────────────────────────────────────────────────

class TestArchetypeMagnitude:
    def test_case1_strong_growth_and_forecast_to_growth_story(self):
        a = _growth_magnitude_archetype("steady_state", _registry(30.8, 11.8), _ranking(), _pol("neutral"), [])
        assert a == "growth_story"

    def test_case2_strong_growth_with_strategic_negative_to_turnaround(self):
        a = _growth_magnitude_archetype("steady_state", _registry(30.8, 11.8), _ranking(),
                                        _pol("mixed"), [_neg_finding("Margin", -20.0)])
        assert a == "turnaround"

    def test_case3_flat_stays_steady(self):
        a = _growth_magnitude_archetype("steady_state", _registry(2.0, 1.0), _ranking(), _pol("neutral"), [])
        assert a == "steady_state"

    def test_polarity_guard_preserved_negative_not_promoted(self):
        # Even with positive figures, a negative-dominant verdict is never promoted.
        a = _growth_magnitude_archetype("steady_state", _registry(30.8, 11.8), _ranking(), _pol("negative"), [])
        assert a == "steady_state"

    def test_decided_story_not_overridden(self):
        a = _growth_magnitude_archetype("risk_alert", _registry(30.8, 11.8), _ranking(), _pol("neutral"), [])
        assert a == "risk_alert"

    def test_forecast_negative_does_not_promote(self):
        # Strong history but declining forecast → not a clean growth story; stays steady.
        a = _growth_magnitude_archetype("steady_state", _registry(30.8, -4.0), _ranking(), _pol("neutral"), [])
        assert a == "steady_state"

    def test_low_importance_metric_does_not_drive(self):
        # The lead strategic figure is flat; a non-strategic metric can't promote.
        reg = FigureRegistry(
            figures={"Revenue": Figure(id="revenue", metric="Revenue", delta_pct=1.0, forecast_growth=0.5),
                     "Freight": Figure(id="freight", metric="Freight", delta_pct=40.0, forecast_growth=30.0)},
            lead_forecast_metric="Revenue")
        a = _growth_magnitude_archetype("steady_state", reg, _ranking(), _pol("neutral"), [])
        assert a == "steady_state"

    def test_non_strategic_negative_ignored_for_turnaround(self):
        # A big negative on a tier>2 metric must not flip growth_story → turnaround.
        a = _growth_magnitude_archetype("steady_state", _registry(30.8, 11.8), _ranking(),
                                        _pol("neutral"), [_neg_finding("Freight", -30.0)])
        assert a == "growth_story"


# ── A.6 timeframe labels ────────────────────────────────────────────────────────

class TestTimeframeLabels:
    def test_deck_kpi_card_has_timeframe(self):
        from schema_assembler.presentation_builder import _kpi_item_from_measure
        reg = _registry()
        measure = SimpleNamespace(suggested_title="Revenue", column="Revenue",
                                  format_hint=SimpleNamespace(value="currency"))
        item = _kpi_item_from_measure(None, measure, None, reg)
        assert item.get("changePercent") == 30.8
        assert item.get("timeframe") == "YoY"          # no unlabeled percentage

    def test_figure_period_is_yoy(self):
        assert _registry().get("Revenue").period == "YoY"
