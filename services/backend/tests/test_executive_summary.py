"""
Executive summary & insight diversification tests (Phase 22.5, slice 6).

Proves: a 3–5 sentence summary covering performance/growth/driver/forecast; insight
diversification across categories; duplicate-story suppression (no repeated revenue
observations); polarity consistency (neutral → steady, no manufactured urgency); forecast
inclusion; and Northwind validation. Pure where possible (fake findings), connector-agnostic.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from dashboard_intelligence.executive_summary import (
    InsightCategory,
    build_executive_briefing,
    build_executive_summary,
    categorize_finding,
    diversify_insights,
)
from dashboard_intelligence.forecast_confidence import ForecastConfidence
from narrative_polarity.models import Polarity, PolarityAssessment


def _f(kind="kpi_move", column="Revenue", dimension=None, severity="info", score=70.0, mag=5.0,
       title="t", detail="d", signal_type=None):
    return SimpleNamespace(kind=kind, column=column, dimension=dimension, severity=severity,
                           score=score, magnitude_pct=mag, title=title, detail=detail,
                           signal_type=signal_type)


def _bundle(findings, polarity=Polarity.NEUTRAL):
    pa = PolarityAssessment(polarity=polarity)
    return SimpleNamespace(findings=findings, polarity=pa, archetype=None)


# ── categorization ─────────────────────────────────────────────────────────────────

def test_categorization_by_dimension_and_kind():
    assert categorize_finding(_f(dimension="Ship Country")) is InsightCategory.GEOGRAPHY
    assert categorize_finding(_f(dimension="Customer Segment")) is InsightCategory.CUSTOMER
    assert categorize_finding(_f(dimension="Category Name")) is InsightCategory.PRODUCT
    assert categorize_finding(_f(column="Units In Stock", dimension=None)) is InsightCategory.INVENTORY
    assert categorize_finding(_f(kind="forecast")) is InsightCategory.FORECAST
    assert categorize_finding(_f(severity="negative", mag=-8.0, dimension=None)) is InsightCategory.RISK
    assert categorize_finding(_f(mag=12.0, dimension=None)) is InsightCategory.GROWTH


# ── diversification ─────────────────────────────────────────────────────────────────

def test_duplicate_revenue_stories_suppressed():
    """Five 'Revenue by <geo>' findings must not all be selected."""
    findings = [_f(column="Revenue", dimension=d, score=80 - i, title=f"Revenue by {d}")
                for i, d in enumerate(["Country", "Region", "City", "State", "Territory"])]
    selected, excluded, diversity = diversify_insights(findings, _bundle(findings).polarity, limit=5)
    geo = [s for s in selected if s.category == "geography"]
    assert len(geo) == 1, f"expected a single geography insight, got {len(geo)}"
    assert excluded                                         # the rest are suppressed, not shown


def test_diversity_spans_categories():
    findings = [
        _f(column="Revenue", dimension="Country", title="rev geo"),
        _f(column="Revenue", dimension="Segment", title="rev cust"),
        _f(column="Quantity", dimension="Category", title="qty prod"),
        _f(kind="forecast", column="Revenue", title="fc"),
        _f(column="Margin", dimension=None, mag=9.0, title="growth"),
    ]
    selected, _, diversity = diversify_insights(findings, _bundle(findings).polarity, limit=5)
    cats = {s.category for s in selected}
    assert len(cats) >= 4                                   # diverse
    assert diversity >= 0.75


def test_polarity_suppresses_risk_when_not_allowed():
    """A neutral business must not surface alarmist risk insights (no manufactured urgency)."""
    findings = [_f(severity="negative", mag=-15.0, dimension=None, column="Churn", title="risk",
                   score=90),
                _f(column="Revenue", dimension="Country", title="geo", score=60)]
    selected, _, _ = diversify_insights(findings, _bundle(findings, Polarity.NEUTRAL).polarity, limit=2)
    # The geo insight should outrank the (polarity-gated) risk one.
    assert selected[0].category != "risk"


def test_risk_surfaces_when_polarity_negative():
    findings = [_f(severity="negative", mag=-15.0, dimension=None, column="Churn", title="risk",
                   score=90)]
    selected, _, _ = diversify_insights(findings, _bundle(findings, Polarity.NEGATIVE).polarity, limit=3)
    assert any(s.category == "risk" for s in selected)


# ── summary ─────────────────────────────────────────────────────────────────────────

def test_summary_is_three_to_five_sentences_and_covers_aspects():
    findings = [_f(column="Revenue", dimension="Country", detail="Western Europe leads at 31%")]
    sig = SimpleNamespace(delta_pct=4.2, period_label="YoY")
    fc = {"Revenue": ForecastConfidence(measure="Revenue", horizon=12, grain="month",
                                        projected_value=120, projected_growth_pct=14.2,
                                        forecast_quality=0.8, quality_label="high", renderable=True)}
    summary, reason = build_executive_summary(
        "Revenue", 448_000_000, "currency", "month", _bundle(findings, Polarity.POSITIVE), sig, fc)
    n = len([s for s in summary.split(". ") if s.strip()])   # sentence count (not decimal points)
    assert 3 <= n <= 5
    assert "Revenue stands at" in summary
    assert "14.2%" in summary                               # forecast outlook
    assert "up 4.2%" in summary                             # growth (positive framing)


def test_summary_neutral_does_not_manufacture_urgency():
    findings = [_f(column="Revenue", dimension="Country", detail="x")]
    sig = SimpleNamespace(delta_pct=-0.3, period_label="YoY")
    summary, _ = build_executive_summary(
        "Revenue", 1_000_000, "currency", "month", _bundle(findings, Polarity.NEUTRAL), sig, {})
    assert "steady posture" in summary
    assert "broadly stable" in summary
    assert "attention" not in summary and "concern" not in summary


def test_briefing_explainability_shape():
    findings = [_f(column="Revenue", dimension="Country"), _f(column="Quantity", dimension="Category")]
    b = build_executive_briefing(headline="Revenue", headline_value=1e6, headline_format="currency",
                                 grain="month", fb=_bundle(findings), time_signal=None,
                                 forecasts={}, limit=5)
    assert b.summary and b.summary_reason
    assert isinstance(b.diversity_score, float)
    assert all(hasattr(cf, "category") for cf in b.selected)


# ── Northwind ───────────────────────────────────────────────────────────────────────

def test_northwind_executive_summary():
    import asyncio
    import os
    if not os.path.exists("/app/data/northwind.db"):
        return
    from data_connectors import ConnectionConfig, SourceKind
    from query_dashboard.builder import build_query_dashboard
    from query_dashboard.forecast_enrich import forecasts_for
    cfg = ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/northwind.db")
    fcs = asyncio.get_event_loop().run_until_complete(forecasts_for(cfg, "month", 12))
    d = build_query_dashboard(cfg, verbosity="detailed",
                              prompt="revenue growth, customer contribution, demand forecasting",
                              forecasts=fcs)
    # DS v2 hierarchy: KPI Overview leads (the metric anchor), Executive Summary follows it.
    # Both sections are present; the briefing is no longer the top section.
    ids = [s["id"] for s in d["sections"]]
    assert ids[0] == "kpi_overview"
    assert "executive_summary" in ids
    assert ids.index("kpi_overview") < ids.index("executive_summary")
    es = d["executiveSummary"]
    assert es["summary"].startswith("Revenue stands at")
    assert "steady posture" in es["summary"]                # Northwind is neutral
    # No repeated revenue observation in the same category.
    cat_cols = [(f["category"], f["column"]) for f in es["selectedFindings"]]
    assert len(cat_cols) == len(set(cat_cols)), f"repeated observation: {cat_cols}"
