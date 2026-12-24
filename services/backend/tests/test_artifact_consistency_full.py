"""
Phase 28 P8 — tests for the FULL artifact consistency gate (verify_consistency).

Verifies archetype + top insights + recommendations + forecast metric + narrative across
dashboard / presentation / memo against the AnalyticsBundle (source of truth). Divergence is
realigned from the bundle; diagnostics are {passed, mismatches, repaired}.

Run: pytest tests/test_artifact_consistency_full.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from enterprise_narrative.artifact_consistency import FullConsistencyReport, verify_consistency


# ── Fakes ─────────────────────────────────────────────────────────────────────

def _insight(metric, observation=None):
    return SimpleNamespace(metric=metric, observation=observation or f"{metric} moved 10%.",
                           driver="driver", impact="impact", severity="high",
                           confidence=0.7, polarity="positive", category="growth",
                           magnitude_pct=10.0, source_kind="kpi_move",
                           model_dump=lambda: {"metric": metric, "observation": observation or f"{metric} moved 10%."})


def _rec(metric):
    return SimpleNamespace(metric=metric, action=f"Act on {metric}", rationale="why",
                           expected_impact="impact", urgency="high", confidence=0.7,
                           model_dump=lambda: {"metric": metric, "action": f"Act on {metric}",
                                               "urgency": "high"})


def _forecast(metric="Revenue", growth=15.0, horizon=12):
    return SimpleNamespace(projected_growth_pct=growth, horizon=horizon, measure=metric)


def _bundle(archetype="growth_story", insight_metrics=("Revenue", "Orders"),
            forecast_metric="Revenue", arc_title="Growth Story"):
    return SimpleNamespace(
        archetype_id=archetype,
        insights=[_insight(m) for m in insight_metrics],
        forecasts={forecast_metric: _forecast(forecast_metric)},
        arc=SimpleNamespace(title=arc_title),
    )


def _plan(rec_metrics=("Revenue", "Orders")):
    return SimpleNamespace(recommendations=[_rec(m) for m in rec_metrics])


def _artifact(aid, kind):
    return SimpleNamespace(id=aid, kind=kind)


def _session(bundle=None, plan=None, schemas=None, artifacts=None):
    return SimpleNamespace(analytics_bundle=bundle, analysis_plan=plan,
                           schemas=schemas or {}, artifacts=artifacts or [])


def _consistent_schemas():
    """Three surfaces all already aligned to the bundle (the Phase 28 norm)."""
    ei = [{"metric": "Revenue"}, {"metric": "Orders"}]
    recs = [{"metric": "Revenue"}, {"metric": "Orders"}]
    return {
        "dash-1": {"archetype": "growth_story", "executiveInsights": ei, "recommendations": recs,
                   "forecastNarrative": {"metric": "Revenue", "headline": "Revenue grows"}},
        "pres-1": {"archetype": "growth_story", "executiveInsights": ei, "recommendations": recs,
                   "narrativeArc": {"title": "Growth Story"},
                   "slides": [{"id": "section_resolution", "forecastOutlook": "Revenue is projected to grow"}]},
        "memo-1": {"archetype": "growth_story",
                   "highlights": [{"title": "Revenue moved 10%."}, {"title": "Orders moved 10%."}],
                   "recommendations": [{"title": "Act on Revenue", "detail": ""},
                                       {"title": "Act on Orders", "detail": ""}],
                   "outlook": "Revenue is projected to grow 15%."},
    }


def _full_session(schemas=None):
    schemas = schemas or _consistent_schemas()
    arts = [_artifact("dash-1", "dashboard"), _artifact("pres-1", "presentation"),
            _artifact("memo-1", "memo")]
    return _session(_bundle(), _plan(), schemas, arts)


# ── No bundle ─────────────────────────────────────────────────────────────────

def test_no_bundle_passes():
    r = verify_consistency(_session(bundle=None))
    assert isinstance(r, FullConsistencyReport)
    assert r.passed is True


# ── Already consistent ─────────────────────────────────────────────────────────

class TestConsistent:
    def test_consistent_passes_no_mismatches(self):
        r = verify_consistency(_full_session())
        assert r.passed is True
        assert r.mismatches == []

    def test_canonical_fingerprint_populated(self):
        r = verify_consistency(_full_session())
        assert r.canonical["archetype"] == "growth_story"
        assert r.canonical["insightMetrics"] == ["Revenue", "Orders"]
        assert r.canonical["recommendationMetrics"] == ["Revenue", "Orders"]
        assert r.canonical["forecast"]["metric"] == "Revenue"
        assert r.canonical["narrative"] == "Growth Story"

    def test_every_surface_stamped_with_canonical(self):
        s = _full_session()
        verify_consistency(s)
        for sch in s.schemas.values():
            assert sch["consistency"]["archetype"] == "growth_story"
            assert sch["consistency"]["insightMetrics"] == ["Revenue", "Orders"]

    def test_memo_prose_matches_canonical(self):
        # memo highlights/outlook (prose) should be recognized as consistent, not false-flagged
        r = verify_consistency(_full_session())
        memo_mm = [m for m in r.mismatches if m.artifact_kind == "memo"]
        assert memo_mm == []


# ── Divergence detected + realigned ───────────────────────────────────────────

class TestDivergenceRepaired:
    def test_archetype_divergence_repaired(self):
        sch = _consistent_schemas()
        sch["dash-1"]["archetype"] = "risk_alert"        # diverged
        s = _full_session(sch)
        r = verify_consistency(s)
        arch_mm = [m for m in r.mismatches if m.dimension == "archetype"]
        assert arch_mm and arch_mm[0].repaired is True
        assert s.schemas["dash-1"]["archetype"] == "growth_story"   # realigned from bundle
        assert r.passed is True                           # repaired ⇒ passed

    def test_insights_divergence_repaired(self):
        sch = _consistent_schemas()
        sch["dash-1"]["executiveInsights"] = [{"metric": "Discount"}]   # wrong insights
        s = _full_session(sch)
        r = verify_consistency(s)
        ins_mm = [m for m in r.mismatches if m.dimension == "insights"]
        assert ins_mm and ins_mm[0].repaired is True
        metrics = [i["metric"] for i in s.schemas["dash-1"]["executiveInsights"]]
        assert metrics == ["Revenue", "Orders"]            # realigned from bundle

    def test_recommendations_divergence_repaired(self):
        sch = _consistent_schemas()
        sch["pres-1"]["recommendations"] = [{"metric": "Freight"}]      # wrong recs
        s = _full_session(sch)
        r = verify_consistency(s)
        rec_mm = [m for m in r.mismatches if m.dimension == "recommendations"]
        assert rec_mm and rec_mm[0].repaired is True
        metrics = [r_["metric"] for r_ in s.schemas["pres-1"]["recommendations"]]
        assert metrics == ["Revenue", "Orders"]

    def test_forecast_metric_divergence_flagged(self):
        sch = _consistent_schemas()
        sch["dash-1"]["forecastNarrative"] = {"metric": "Freight", "headline": "x"}
        s = _full_session(sch)
        r = verify_consistency(s)
        fc_mm = [m for m in r.mismatches if m.dimension == "forecast"]
        assert fc_mm and fc_mm[0].expected == "Revenue" and fc_mm[0].actual == "Freight"

    def test_narrative_divergence_flagged(self):
        sch = _consistent_schemas()
        sch["pres-1"]["narrativeArc"] = {"title": "Risk Briefing"}
        s = _full_session(sch)
        r = verify_consistency(s)
        nm = [m for m in r.mismatches if m.dimension == "narrative"]
        assert nm and nm[0].expected == "Growth Story"

    def test_multiple_dimensions_repaired(self):
        sch = _consistent_schemas()
        sch["memo-1"]["archetype"] = "turnaround"
        sch["dash-1"]["executiveInsights"] = [{"metric": "Wrong"}]
        s = _full_session(sch)
        r = verify_consistency(s)
        assert len(r.mismatches) >= 2
        assert r.passed is True                            # all repaired
        assert s.schemas["memo-1"]["archetype"] == "growth_story"


# ── Report shape ──────────────────────────────────────────────────────────────

class TestReportShape:
    def test_report_has_diagnostics(self):
        r = verify_consistency(_full_session())
        for f in ("passed", "mismatches", "repaired"):
            assert hasattr(r, f)

    def test_checked_ids_lists_all_artifacts(self):
        r = verify_consistency(_full_session())
        assert set(r.checked_ids) == {"dash-1", "pres-1", "memo-1"}

    def test_missing_schema_skipped(self):
        s = _full_session()
        s.artifacts.append(_artifact("ghost", "dashboard"))   # no schema
        r = verify_consistency(s)
        assert "ghost" not in r.checked_ids
