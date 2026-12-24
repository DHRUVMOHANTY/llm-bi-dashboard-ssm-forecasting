"""
Phase 34.5 — Canonical resolution ENFORCEMENT.

Proves the contradiction is resolved before it reaches the user (not merely detected):
  * resolution picks the authoritative value (dashboard -3.7 over memo +22.5)
  * the memo's "+22.5% gain / double down" prose is rewritten/suppressed
  * a stat slide's "+60%" headline is forced to agree with its "-60%" caption
  * the end-to-end enforce loop drives the observed package to score >95, 0 critical
  * hard block fires only when a critical contradiction SURVIVES resolution
"""
from __future__ import annotations

from fact_registry import (
    Fact, FactRegistry, MetricContext, ABSOLUTE, YOY,
    resolve, rewrite_surface, enforce_package, enforce_or_raise, ConsistencyError,
)


def _yoy(metric, val, source):
    return Fact(metric, val, "%", "FY2024→FY2025", YOY, "annual", MetricContext.YOY, source=source)


# ── 34.5.1 canonical selection ─────────────────────────────────────────────────────

def test_resolution_picks_dashboard_over_memo():
    reg = FactRegistry()
    reg.register(_yoy("Revenue", -3.7, "dashboard"))
    reg.register(_yoy("Revenue", 22.5, "memo"))
    res = resolve(reg)
    canon = res.value_for("Revenue", MetricContext.YOY)
    assert canon == -3.7                       # authoritative source wins
    assert any(f.value == 22.5 for f in res.suppressed)
    assert "Revenue" in res.suppressed_metrics


# ── 34.5.2 prose rewrite + dependent-claim suppression ─────────────────────────────

def test_prose_figure_and_verb_rewritten_to_canonical():
    reg = FactRegistry()
    reg.register(_yoy("Revenue", -3.7, "dashboard"))   # canonical
    reg.register(_yoy("Revenue", 22.5, "memo"))
    res = resolve(reg)
    memo = {"sections": [{"paragraphs": [
        "Revenue rose 22.5% year-over-year — a notable shift from the prior period.",
    ]}]}
    _, changes = rewrite_surface(memo, res)
    txt = memo["sections"][0]["paragraphs"][0]
    assert "22.5%" not in txt
    assert "declined 3.7%" in txt.lower()              # verb corrected with the sign
    assert changes


def test_dependent_growth_claim_is_suppressed_not_faked():
    reg = FactRegistry()
    reg.register(_yoy("Revenue", -3.7, "dashboard"))
    reg.register(_yoy("Revenue", 22.5, "memo"))
    res = resolve(reg)
    memo = {"actions": [
        "Double down on the segments driving Revenue's 22.5% gain — fund capacity now.",
        "Monitor regional concentration.",
    ]}
    rewrite_surface(memo, res)
    joined = " ".join(memo["actions"]).lower()
    assert "double down" not in joined                 # premise flipped → suppressed
    assert "monitor regional concentration" in joined   # unrelated sentence kept


# ── 34.5.3 hero enforcement ────────────────────────────────────────────────────────

def test_hero_headline_forced_to_agree_with_caption():
    res = resolve(FactRegistry())   # no canonical needed for hero sign reconciliation
    deck = {"slides": [{
        "type": "stat", "label": "Revenue", "value": "$3.0K",
        "change": 60.0, "trend": "positive",
        "context": "Revenue moved -60.0% across the analysed period.",
    }]}
    _, changes = rewrite_surface(deck, res)
    hero = deck["slides"][0]
    assert hero["change"] == -60.0                     # headline now matches caption sign
    assert hero["trend"] == "negative"
    assert changes


# ── 34.5.6 / 34.5.7 end-to-end enforcement on the observed package ─────────────────

def test_enforce_resolves_observed_contradiction_to_high_score():
    dashboard = {"widgets": [
        {"type": "kpi", "metric": "Revenue", "format": "currency",
         "computedData": {"value": 2328.0, "changePercent": -3.7},
         "comparison": {"label": "YoY", "changePercent": -3.7}},
    ]}
    memo = {"metrics": [{"label": "Revenue", "change": 22.5, "format": "currency"}],
            "sections": [{"paragraphs": [
                "Revenue rose 22.5% year-over-year — a notable shift from the prior period.",
                "Double down on the segments driving Revenue's 22.5% gain.",
            ]}]}
    result = enforce_package(dashboard=dashboard, presentation=None, memo=memo, hard_block=True)
    # after rewriting, no critical contradiction remains and the score clears 95
    assert result.report.critical_contradictions == 0, result.report.to_dict()
    assert result.report.surface_consistency_score > 95
    assert result.report.passed
    assert result.failure is None
    # the memo's structured + prose figures now match the dashboard's -3.7
    assert memo["metrics"][0]["change"] == -3.7
    assert "22.5%" not in " ".join(memo["sections"][0]["paragraphs"])


def test_hard_block_fires_only_on_unresolvable_conflict():
    # Two rendered CURRENT totals that the structured rewrite does NOT reconcile (it corrects
    # change %, not rendered KPI levels) → a critical total_mismatch SURVIVES → block.
    dashboard = {"widgets": [
        {"type": "kpi", "metric": "Revenue", "format": "currency",
         "computedData": {"value": 2328.0}},
        {"type": "kpi", "metric": "Revenue", "format": "currency",
         "computedData": {"value": 3000.0}},     # second total for the same metric
    ]}
    result = enforce_package(dashboard=dashboard, hard_block=True)
    assert result.report.critical_contradictions > 0
    assert result.failure is not None and result.failure.blocked
    # strict mode raises with the same report
    try:
        enforce_or_raise(dashboard={"widgets": [
            {"type": "kpi", "metric": "Revenue", "format": "currency",
             "computedData": {"value": 2328.0}},
            {"type": "kpi", "metric": "Revenue", "format": "currency",
             "computedData": {"value": 3000.0}}]})
        assert False, "expected ConsistencyError"
    except ConsistencyError as e:
        assert e.report.critical_contradictions > 0


def test_clean_package_is_not_rewritten_and_passes():
    dashboard = {"widgets": [
        {"type": "kpi", "metric": "Revenue", "format": "currency",
         "computedData": {"value": 2328.0, "changePercent": -3.7},
         "comparison": {"label": "YoY", "changePercent": -3.7}},
    ]}
    memo = {"metrics": [{"label": "Revenue", "change": -3.7, "format": "currency"}]}
    result = enforce_package(dashboard=dashboard, memo=memo, hard_block=True)
    assert result.report.passed
    assert result.failure is None
    assert not result.changes        # nothing to rewrite in a consistent package
