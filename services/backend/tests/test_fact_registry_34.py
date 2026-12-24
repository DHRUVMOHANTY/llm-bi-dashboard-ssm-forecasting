"""
Phase 34 — Canonical Fact Registry & cross-surface consistency.

These tests reproduce the EXACT contradiction observed on Chinook —
  Revenue  -3.7%  (dashboard YoY)
  Revenue +22.5%  (memo "what the data shows", same YoY context)
  Revenue -60.0%  (presentation, full-period)
  Revenue -10.7%  (forecast)
— and prove the detector (a) blocks the genuine +22.5 vs -3.7 conflict, (b) does NOT
flag the three honest-but-different-context facts as a conflict, and (c) every fact
renders with a context label.
"""
from __future__ import annotations

import pytest

from fact_registry import (
    Fact, FactRegistry, MetricContext, ABSOLUTE, YOY, FORECAST, SHARE, CONTRIBUTION,
    context_label, render, build_trust_report, harvest_package,
)


def _yoy(metric, val, source):
    return Fact(metric, val, "%", "FY2024→FY2025", YOY, "annual", MetricContext.YOY, source=source)


# ── 34.3 check 1: sign conflict (the +22.5 vs -3.7 bug) ─────────────────────────────

def test_sign_conflict_is_critical_and_blocks():
    reg = FactRegistry()
    reg.register(_yoy("Revenue", -3.7, "dashboard"))
    reg.register(_yoy("Revenue", 22.5, "memo"))      # same context, opposite sign
    report = build_trust_report(reg)
    assert report.critical_contradictions >= 1
    assert report.blocks_output
    assert any(c.kind == "sign_conflict" for c in report.contradictions)
    assert report.surface_consistency_score < 90


def test_three_honest_facts_different_contexts_do_not_conflict():
    """-3.7% YoY, -60% full-period, -11% forecast are different CONTEXTS → no conflict."""
    reg = FactRegistry()
    reg.register(_yoy("Revenue", -3.7, "dashboard"))
    reg.register(Fact("Revenue", -60.0, "%", "FY2021→FY2025", "period", "total",
                      MetricContext.CURRENT, source="presentation"))  # full-period level-change
    reg.register(Fact("Revenue", -10.7, "%", "next_12_months", FORECAST, "monthly",
                      MetricContext.FORECAST_DELTA, source="forecast"))
    report = build_trust_report(reg)
    # No same-context value clash among these (YoY appears once).
    assert not any(c.kind == "sign_conflict" for c in report.contradictions)


# ── 34.3 check 2: same-context magnitude mismatch ──────────────────────────────────

def test_same_context_magnitude_mismatch_is_major():
    reg = FactRegistry()
    reg.register(_yoy("Revenue", -3.7, "dashboard"))
    reg.register(_yoy("Revenue", -5.2, "memo"))
    report = build_trust_report(reg)
    assert any(c.kind == "value_mismatch" and c.severity == "major"
               for c in report.contradictions)


# ── 34.3 check 3: contribution/share rendered as growth ────────────────────────────

def test_share_used_as_growth_is_critical():
    reg = FactRegistry()
    reg.register(Fact("Revenue", 98.0, "%", "period", SHARE, "total",
                      MetricContext.SEGMENT_SHARE, source="dashboard"))
    reg.register(_yoy("Revenue", 98.0, "memo"))      # 98% share reused as YoY growth
    report = build_trust_report(reg)
    assert report.critical_contradictions >= 1
    assert any(c.kind == "share_as_growth" for c in report.contradictions)


# ── 34.3 check 4: forecast level vs forecast % inconsistent ─────────────────────────

def test_cross_grain_forecast_reconcile_is_suppressed():
    # Phase 51F: a MONTHLY forecast level compared against an ANNUAL current is a cross-grain
    # comparison — its implied % is fabricated (the HPCL "-93%" class), so it must be SUPPRESSED
    # with a traceable reason, NOT reported as a contradiction.
    reg = FactRegistry()
    reg.register(Fact("Revenue", 2328.0, "USD", "FY2025", ABSOLUTE, "annual",
                      MetricContext.CURRENT, source="dashboard"))
    reg.register(Fact("Revenue", 34.48, "USD", "horizon", FORECAST, "monthly",
                      MetricContext.FORECAST, source="dashboard"))      # tiny monthly value
    reg.register(Fact("Revenue", -10.7, "%", "next_12_months", FORECAST, "monthly",
                      MetricContext.FORECAST_DELTA, source="dashboard"))  # but only -10.7%
    report = build_trust_report(reg)
    assert not any(c.kind == "forecast_reconcile" for c in report.contradictions)
    assert any(s.get("check") == "forecast_reconcile" for s in report.suppressed_comparisons)


def test_same_grain_forecast_reconcile_still_fires():
    # A genuine SAME-grain inconsistency (annual level implies +28.9% but the stated forecast
    # change is -10.7%) is still a valid comparison and must still be caught.
    reg = FactRegistry()
    reg.register(Fact("Revenue", 2328.0, "USD", "FY2025", ABSOLUTE, "annual",
                      MetricContext.CURRENT, source="dashboard"))
    reg.register(Fact("Revenue", 3000.0, "USD", "horizon", FORECAST, "annual",
                      MetricContext.FORECAST, source="dashboard"))      # +28.9% implied
    reg.register(Fact("Revenue", -10.7, "%", "next_12_months", FORECAST, "annual",
                      MetricContext.FORECAST_DELTA, source="dashboard"))  # but stated -10.7%
    report = build_trust_report(reg)
    assert any(c.kind == "forecast_reconcile" for c in report.contradictions)


# ── 34.3 check 5: different totals across surfaces ─────────────────────────────────

def test_different_totals_is_critical():
    reg = FactRegistry()
    reg.register(Fact("Revenue", 2328.0, "USD", "FY2025", ABSOLUTE, "annual",
                      MetricContext.CURRENT, source="dashboard"))
    reg.register(Fact("Revenue", 3000.0, "USD", "FY2025", ABSOLUTE, "annual",
                      MetricContext.CURRENT, source="presentation"))  # $3.0K standout slide
    report = build_trust_report(reg)
    assert report.critical_contradictions >= 1
    assert any(c.kind == "total_mismatch" for c in report.contradictions)


# ── 34.4 labeling: never an unlabeled % / forecast ─────────────────────────────────

def test_every_context_gets_a_label():
    cases = [
        Fact("Revenue", 2328.0, "USD", "FY2025", ABSOLUTE, "annual", MetricContext.CURRENT),
        _yoy("Revenue", -3.7, "dashboard"),
        Fact("Revenue", -10.7, "%", "next_12_months", FORECAST, "monthly",
             MetricContext.FORECAST_DELTA),
        Fact("Revenue", 34.0, "USD", "horizon", FORECAST, "quarterly", MetricContext.FORECAST),
        Fact("USA", 22.0, "%", "period", SHARE, "total", MetricContext.SEGMENT_SHARE),
    ]
    for f in cases:
        label = context_label(f)
        assert label and label.strip()
        # a percentage must never be presented without a comparison word
        if f.unit == "%":
            assert any(w in label.lower() for w in ("change", "% of", "forecast"))
    # forecast value carries its grain in the rendering
    fc = Fact("Revenue", 34.0, "USD", "horizon", FORECAST, "quarterly", MetricContext.FORECAST)
    assert "quarter" in render(fc).lower()


# ── 34.5 parity: same facts in/out → consistent, score 100, no block ───────────────

def test_clean_package_scores_high_and_passes():
    reg = FactRegistry()
    reg.register(Fact("Revenue", 2328.0, "USD", "FY2025", ABSOLUTE, "annual",
                      MetricContext.CURRENT, source="dashboard"))
    reg.register(Fact("Revenue", 2328.0, "USD", "FY2025", ABSOLUTE, "annual",
                      MetricContext.CURRENT, source="memo"))            # reused, identical
    reg.register(_yoy("Revenue", -3.7, "dashboard"))
    reg.register(_yoy("Revenue", -3.7, "memo"))                        # reused, identical
    report = build_trust_report(reg)
    assert report.critical_contradictions == 0
    assert not report.blocks_output
    assert report.surface_consistency_score >= 90
    assert report.passed
    assert report.fact_reuse_rate > 0      # surfaces drew from shared facts


# ── 34.2 / harvest: prose-rendered +22.5 vs dashboard -3.7 is caught end-to-end ─────

def test_harvest_catches_prose_contradiction_across_surfaces():
    dashboard = {"widgets": [
        {"type": "kpi", "metric": "Revenue", "format": "currency",
         "computedData": {"value": 2328.0, "changePercent": -3.7},
         "comparison": {"label": "YoY"}},
    ]}
    memo = {"sections": [{"paragraphs": [
        "Revenue rose 22.5% year-over-year — a notable shift from the prior period.",
    ]}]}
    reg = harvest_package(dashboard=dashboard, memo=memo)
    report = build_trust_report(reg)
    assert report.blocks_output, report.to_dict()
    assert any(c.kind == "sign_conflict" and c.metric.lower().startswith("revenue")
               for c in report.contradictions)


def test_trust_report_shape_for_debug_output():
    reg = FactRegistry()
    reg.register(_yoy("Revenue", -3.7, "dashboard"))
    d = build_trust_report(reg).to_dict()
    for k in ("fact_count", "fact_reuse_rate", "contradictions_found",
              "critical_contradictions", "suppressed_metrics",
              "surface_consistency_score", "blocks_output", "passed"):
        assert k in d
