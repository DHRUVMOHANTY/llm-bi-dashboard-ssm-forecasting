"""
Evidence Coverage Sprint — tests for the new additive evidence_coverage package.

Covers: candidate selection (ranked, capped), per-metric evidence assembly (forecast/driver/
risk/recommendation), graceful degradation when ranking is missing, non-fatal behavior when a
sub-engine raises, and that ``driver_engine.build_drivers``'s new ``metric`` override preserves
its exact previous behavior when omitted.

Run: pytest tests/test_evidence_coverage.py -q
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest

from evidence_coverage.engine import _candidate_metrics, build_evidence_coverage
from evidence_coverage.models import EvidenceCoverage, MetricEvidence


@dataclass
class _FakeProfile:
    name: str
    importance_score: float


@dataclass
class _FakeRanking:
    profiles: list = field(default_factory=list)


@dataclass
class _FakeForecast:
    renderable: bool
    reason: str | None = None
    projected_growth_pct: float | None = None


# ── _candidate_metrics ──────────────────────────────────────────────────────────

class TestCandidateMetrics:
    def test_ranked_most_important_first(self):
        ranking = _FakeRanking(profiles=[
            _FakeProfile("Low", 10.0), _FakeProfile("High", 90.0), _FakeProfile("Mid", 50.0),
        ])
        assert _candidate_metrics(ranking, cap=10) == ["High", "Mid", "Low"]

    def test_respects_cap(self):
        ranking = _FakeRanking(profiles=[_FakeProfile(f"M{i}", float(i)) for i in range(10)])
        out = _candidate_metrics(ranking, cap=3)
        assert len(out) == 3
        assert out == ["M9", "M8", "M7"]

    def test_none_ranking_returns_empty(self):
        assert _candidate_metrics(None, cap=10) == []


# ── build_evidence_coverage ──────────────────────────────────────────────────────

class TestBuildEvidenceCoverage:
    def test_no_ranking_returns_empty_coverage(self):
        result = asyncio.run(build_evidence_coverage(
            config=object(), ranking=None, bundle=None))
        assert isinstance(result, EvidenceCoverage)
        assert result.candidates == []
        assert result.by_metric == {}

    def test_populates_evidence_per_candidate(self, monkeypatch):
        ranking = _FakeRanking(profiles=[_FakeProfile("Revenue", 100.0), _FakeProfile("Cost", 50.0)])

        async def fake_get_forecasts(config, measures, grain="month"):
            return {"Revenue": _FakeForecast(renderable=True, projected_growth_pct=5.0),
                    "Cost": _FakeForecast(renderable=False, reason="insufficient history")}

        fake_orchestrator = type("O", (), {"get_forecasts": staticmethod(fake_get_forecasts)})()
        monkeypatch.setattr("enterprise_narrative.orchestrator", fake_orchestrator)
        monkeypatch.setattr("driver_engine.engine.build_drivers",
                            lambda config, **kw: [f"driver-for-{kw.get('metric')}"])
        monkeypatch.setattr("risk_engine.engine.build_risks",
                            lambda **kw: [f"risk-for-{kw.get('lead_metric')}"])
        monkeypatch.setattr("recommendation_engine.engine.build_recommendations",
                            lambda **kw: [f"rec-for-{kw.get('lead_metric')}"])

        result = asyncio.run(build_evidence_coverage(
            config=object(), ranking=ranking, bundle=None, cap=10))

        assert result.candidates == ["Revenue", "Cost"]
        rev = result.by_metric["Revenue"]
        assert rev.forecast is not None and rev.forecast.projected_growth_pct == 5.0
        assert rev.forecast_unavailable_reason is None
        assert rev.drivers == ["driver-for-Revenue"]
        assert rev.risks == ["risk-for-Revenue"]
        assert rev.recommendations == ["rec-for-Revenue"]

        cost = result.by_metric["Cost"]
        assert cost.forecast is None
        assert cost.forecast_unavailable_reason == "insufficient history"

    def test_missing_forecast_entry_gets_generic_reason(self, monkeypatch):
        ranking = _FakeRanking(profiles=[_FakeProfile("Orphan", 1.0)])

        async def fake_get_forecasts(config, measures, grain="month"):
            return {}

        fake_orchestrator = type("O", (), {"get_forecasts": staticmethod(fake_get_forecasts)})()
        monkeypatch.setattr("enterprise_narrative.orchestrator", fake_orchestrator)
        monkeypatch.setattr("driver_engine.engine.build_drivers", lambda config, **kw: [])
        monkeypatch.setattr("risk_engine.engine.build_risks", lambda **kw: [])
        monkeypatch.setattr("recommendation_engine.engine.build_recommendations", lambda **kw: [])

        result = asyncio.run(build_evidence_coverage(config=object(), ranking=ranking, bundle=None))
        assert result.by_metric["Orphan"].forecast_unavailable_reason == "no forecast computed for this metric"

    def test_per_metric_engine_failure_is_non_fatal(self, monkeypatch):
        """A raising sub-engine must not sink the whole computation — matches intelligence_layer's
        own _safe_build_* discipline."""
        ranking = _FakeRanking(profiles=[_FakeProfile("Flaky", 1.0)])

        async def fake_get_forecasts(config, measures, grain="month"):
            return {}

        fake_orchestrator = type("O", (), {"get_forecasts": staticmethod(fake_get_forecasts)})()
        monkeypatch.setattr("enterprise_narrative.orchestrator", fake_orchestrator)

        def _boom(*a, **kw):
            raise RuntimeError("engine hiccup")

        monkeypatch.setattr("driver_engine.engine.build_drivers", _boom)
        monkeypatch.setattr("risk_engine.engine.build_risks", _boom)
        monkeypatch.setattr("recommendation_engine.engine.build_recommendations", _boom)

        result = asyncio.run(build_evidence_coverage(config=object(), ranking=ranking, bundle=None))
        assert result.by_metric["Flaky"].drivers == []
        assert result.by_metric["Flaky"].risks == []
        assert result.by_metric["Flaky"].recommendations == []

    def test_orchestrator_failure_is_non_fatal(self, monkeypatch):
        ranking = _FakeRanking(profiles=[_FakeProfile("M", 1.0)])

        async def _boom(config, measures, grain="month"):
            raise RuntimeError("mamba unavailable")

        fake_orchestrator = type("O", (), {"get_forecasts": staticmethod(_boom)})()
        monkeypatch.setattr("enterprise_narrative.orchestrator", fake_orchestrator)
        monkeypatch.setattr("driver_engine.engine.build_drivers", lambda config, **kw: [])
        monkeypatch.setattr("risk_engine.engine.build_risks", lambda **kw: [])
        monkeypatch.setattr("recommendation_engine.engine.build_recommendations", lambda **kw: [])

        result = asyncio.run(build_evidence_coverage(config=object(), ranking=ranking, bundle=None))
        assert result.by_metric["M"].forecast is None


# ── MetricEvidence / EvidenceCoverage to_dict ────────────────────────────────────

class TestModels:
    def test_metric_evidence_to_dict(self):
        me = MetricEvidence(metric="Revenue", forecast=_FakeForecast(renderable=True),
                            drivers=[1], risks=[1, 2], recommendations=[])
        d = me.to_dict()
        assert d["metric"] == "Revenue"
        assert d["hasForecast"] is True
        assert d["driverCount"] == 1
        assert d["riskCount"] == 2
        assert d["recommendationCount"] == 0

    def test_evidence_coverage_to_dict(self):
        ec = EvidenceCoverage(candidates=["A"], cap=5,
                              by_metric={"A": MetricEvidence(metric="A")})
        d = ec.to_dict()
        assert d["candidates"] == ["A"]
        assert d["cap"] == 5
        assert "A" in d["byMetric"]


# ── driver_engine.build_drivers's new `metric` override ─────────────────────────

class TestBuildDriversMetricOverride:
    def test_omitted_metric_preserves_old_behavior(self, monkeypatch):
        """No `metric` passed -> still resolves via _lead_metric, exactly as before."""
        from driver_engine import engine as driver_module

        calls = []
        monkeypatch.setattr(driver_module, "_lead_metric", lambda registry, ranking: calls.append(1) or None)
        result = driver_module.build_drivers(config=object(), registry=None, ranking=None, model=None)
        assert calls == [1]
        assert result == []

    def test_explicit_metric_skips_lead_metric_resolution(self, monkeypatch):
        from driver_engine import engine as driver_module

        def _fail(*a, **kw):
            raise AssertionError("_lead_metric should not be called when metric= is explicit")

        monkeypatch.setattr(driver_module, "_lead_metric", _fail)
        # model=None short-circuits after resolving metric, so this only proves the override
        # path is taken (no call to _lead_metric) without needing a real semantic model.
        result = driver_module.build_drivers(config=object(), model=None, metric="Explicit Metric")
        assert result == []


# ── promote_evidence (RFC-003 — Evidence Coverage Promotion) ────────────────────

class _FakeBundle:
    def __init__(self, drivers=None, risks=None, recommendations_v2=None, other="untouched"):
        self.drivers = drivers if drivers is not None else ["old-driver"]
        self.risks = risks if risks is not None else ["old-risk"]
        self.recommendations_v2 = recommendations_v2 if recommendations_v2 is not None else ["old-rec"]
        self.other = other


class TestPromoteEvidence:
    def test_replaces_drivers_risks_recommendations_when_entry_present(self):
        from evidence_coverage.engine import promote_evidence

        bundle = _FakeBundle()
        me = MetricEvidence(metric="Wip Inventory Turns", drivers=["d1", "d2"],
                            risks=["r1"], recommendations=["rec1"])
        ec = EvidenceCoverage(candidates=["Wip Inventory Turns"],
                              by_metric={"Wip Inventory Turns": me})

        changed = promote_evidence(bundle, ec, "Wip Inventory Turns")

        assert changed is True
        assert bundle.drivers == ["d1", "d2"]
        assert bundle.risks == ["r1"]
        assert bundle.recommendations_v2 == ["rec1"]
        assert bundle.other == "untouched"   # no other bundle field is touched

    def test_noop_when_metric_absent_from_by_metric(self):
        """Step 1: 'If absent, perform no action.'"""
        from evidence_coverage.engine import promote_evidence

        bundle = _FakeBundle()
        ec = EvidenceCoverage(candidates=["Revenue"], by_metric={"Revenue": MetricEvidence(metric="Revenue")})

        changed = promote_evidence(bundle, ec, "Some Other Metric")

        assert changed is False
        assert bundle.drivers == ["old-driver"]
        assert bundle.risks == ["old-risk"]
        assert bundle.recommendations_v2 == ["old-rec"]

    def test_noop_when_bundle_or_coverage_or_metric_missing(self):
        from evidence_coverage.engine import promote_evidence

        ec = EvidenceCoverage(by_metric={"Revenue": MetricEvidence(metric="Revenue", drivers=["d"])})
        bundle = _FakeBundle()

        assert promote_evidence(None, ec, "Revenue") is False
        assert promote_evidence(bundle, None, "Revenue") is False
        assert promote_evidence(bundle, ec, "") is False
        assert promote_evidence(bundle, ec, None) is False
        # None of the no-op paths mutated bundle.
        assert bundle.drivers == ["old-driver"]

    def test_respects_materiality_empty_lists_stay_empty(self):
        """Step 3: 'Never fabricate evidence.' An empty evidence_coverage entry promotes as empty,
        not as a fallback to whatever the bundle already had."""
        from evidence_coverage.engine import promote_evidence

        bundle = _FakeBundle()
        me = MetricEvidence(metric="Dispatch Volume", drivers=["d1"], risks=[], recommendations=[])
        ec = EvidenceCoverage(by_metric={"Dispatch Volume": me})

        changed = promote_evidence(bundle, ec, "Dispatch Volume")

        assert changed is True
        assert bundle.drivers == ["d1"]
        assert bundle.risks == []
        assert bundle.recommendations_v2 == []

    def test_byte_identical_when_metric_already_matches_lead(self):
        """Step 4: when ca.metric already equals the metric the narrow path anchored to, the
        promoted bundle must be byte-identical to what was already there — because
        evidence_coverage computed that entry with the SAME driver/risk/recommendation objects
        the narrow path would have produced for the same metric (see ITEM3_IMPACT_ANALYSIS.md's
        argument-by-argument comparison). This test proves it at the promote_evidence boundary:
        promoting an entry that is a copy of the bundle's existing evidence changes nothing
        observable."""
        from evidence_coverage.engine import promote_evidence

        existing_drivers, existing_risks, existing_recs = ["d1", "d2"], ["r1"], ["rec1"]
        bundle = _FakeBundle(drivers=list(existing_drivers), risks=list(existing_risks),
                             recommendations_v2=list(existing_recs))
        me = MetricEvidence(metric="Revenue", drivers=list(existing_drivers),
                            risks=list(existing_risks), recommendations=list(existing_recs))
        ec = EvidenceCoverage(by_metric={"Revenue": me})

        changed = promote_evidence(bundle, ec, "Revenue")

        assert changed is True
        assert bundle.drivers == existing_drivers
        assert bundle.risks == existing_risks
        assert bundle.recommendations_v2 == existing_recs
