"""
Phase 29A.2 + A.3 — tests for the rendered manifest + fail-closed gate.

Proves: every surface emits a renderedFigures manifest; the gate compares manifest to the
Figure Registry; value/forecast drift is REPAIRED from the registry; structural drift
(figure identity / forecast subject / horizon) is REJECTED. Only canonical board figures —
no prose.

Run: pytest tests/test_rendered_consistency.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from enterprise_narrative.artifact_consistency import verify_rendered_consistency
from intelligence_layer.figures import (
    Figure,
    FigureRegistry,
    manifest_for,
    stamp_rendered_figures,
)


def _registry():
    return FigureRegistry(
        figures={
            "Revenue": Figure(id="revenue", metric="Revenue", value=448_000_000.0,
                              value_format="currency", delta_pct=30.8,
                              forecast_value=3_200_000.0, forecast_growth=11.8, forecast_horizon=12),
            "Customer Count": Figure(id="customer_count", metric="Customer Count", value=89.0,
                                     delta_pct=23.7),
        },
        lead_forecast_metric="Revenue",
    )


def _session(*schemas):
    arts, smap = [], {}
    for i, s in enumerate(schemas):
        aid = f"a{i}"
        arts.append(SimpleNamespace(id=aid, kind=s.get("_kind", "dashboard")))
        smap[aid] = s
    return SimpleNamespace(analytics_bundle=SimpleNamespace(figures=_registry()),
                           artifacts=arts, schemas=smap)


def _manifest_schema(kind="dashboard"):
    reg = _registry()
    return {"_kind": kind,
            "renderedFigures": [e.model_dump() for e in manifest_for(reg, ["Revenue", "Customer Count"])]}


# ── Manifest emission (A.2) ────────────────────────────────────────────────────

class TestManifest:
    def test_manifest_for_emits_value_and_forecast(self):
        entries = manifest_for(_registry(), ["Revenue", "Customer Count"])
        roles = [(e.metric, e.role) for e in entries]
        assert ("Revenue", "value") in roles
        assert ("Customer Count", "value") in roles
        assert ("Revenue", "forecast") in roles      # lead forecast auto-included

    def test_stamp_from_figureids(self):
        schema = {"metrics": [{"label": "Revenue", "figureId": "revenue"}],
                  "slides": [{"type": "forecast", "figureId": "revenue"}]}
        stamp_rendered_figures(schema, _registry())
        ids = {e["figure_id"] for e in schema["renderedFigures"]}
        assert "revenue" in ids

    def test_stamp_noop_without_registry(self):
        schema = {"metrics": []}
        stamp_rendered_figures(schema, None)
        assert "renderedFigures" not in schema


# ── Clean pass ─────────────────────────────────────────────────────────────────

class TestCleanPass:
    def test_clean_generation_passes(self):
        s = _session(_manifest_schema("dashboard"), _manifest_schema("memo"))
        r = verify_rendered_consistency(s)
        assert r.passed is True
        assert r.mismatches == []

    def test_no_bundle_passes(self):
        s = SimpleNamespace(analytics_bundle=None, artifacts=[], schemas={})
        assert verify_rendered_consistency(s).passed is True


# ── Repair (value / forecast) ──────────────────────────────────────────────────

class TestRepair:
    def test_wrong_delta_repaired(self):
        sch = _manifest_schema()
        sch["renderedFigures"][0]["delta_pct"] = 999.9
        s = _session(sch)
        r = verify_rendered_consistency(s)
        assert r.passed is True                       # repaired ⇒ still passes
        assert any(m.type == "value" for m in r.repaired)
        assert sch["renderedFigures"][0]["delta_pct"] == 30.8   # realigned from registry

    def test_wrong_value_repaired(self):
        sch = _manifest_schema()
        sch["renderedFigures"][0]["value"] = 1.0
        s = _session(sch)
        r = verify_rendered_consistency(s)
        assert r.passed is True
        assert sch["renderedFigures"][0]["value"] == 448_000_000.0

    def test_wrong_forecast_value_repaired(self):
        sch = _manifest_schema()
        fe = next(e for e in sch["renderedFigures"] if e["role"] == "forecast")
        fe["forecast_value"] = -123.0
        s = _session(sch)
        r = verify_rendered_consistency(s)
        assert r.passed is True
        assert any(m.type == "forecast" for m in r.repaired)
        assert fe["forecast_value"] == 3_200_000.0

    def test_wrong_forecast_growth_repaired(self):
        sch = _manifest_schema()
        fe = next(e for e in sch["renderedFigures"] if e["role"] == "forecast")
        fe["forecast_growth"] = -99.0
        s = _session(sch)
        r = verify_rendered_consistency(s)
        assert r.passed is True
        assert fe["forecast_growth"] == 11.8


# ── Reject (structural) ────────────────────────────────────────────────────────

class TestReject:
    def test_wrong_forecast_metric_rejected(self):
        sch = _manifest_schema()
        fe = next(e for e in sch["renderedFigures"] if e["role"] == "forecast")
        fe["metric"] = "Freight"            # figure_id still 'revenue' → identity mismatch
        s = _session(sch)
        r = verify_rendered_consistency(s)
        assert r.passed is False
        assert r.failed

    def test_unknown_figure_rejected(self):
        sch = {"_kind": "memo", "renderedFigures": [
            {"figure_id": "freight", "metric": "Freight", "value": 1.0, "role": "value"}]}
        s = _session(sch)
        r = verify_rendered_consistency(s)
        assert r.passed is False
        assert any(m.type == "figure_identity" for m in r.failed)

    def test_wrong_horizon_rejected(self):
        sch = _manifest_schema()
        fe = next(e for e in sch["renderedFigures"] if e["role"] == "forecast")
        fe["forecast_horizon"] = 6           # registry is 12
        s = _session(sch)
        r = verify_rendered_consistency(s)
        assert r.passed is False
        assert any(m.type == "horizon" for m in r.failed)

    def test_diagnostics_shape(self):
        sch = _manifest_schema()
        sch["renderedFigures"][0]["value"] = 1.0
        r = verify_rendered_consistency(_session(sch))
        for f in ("passed", "mismatches", "repaired", "failed"):
            assert hasattr(r, f)


# ── Cross-surface identity (the success contract) ──────────────────────────────

def test_three_surfaces_same_figure_same_value():
    d, m, p = _manifest_schema("dashboard"), _manifest_schema("memo"), _manifest_schema("presentation")
    s = _session(d, m, p)
    r = verify_rendered_consistency(s)
    assert r.passed
    # every surface's Revenue value entry equals the registry value
    for sch in (d, m, p):
        rev = next(e for e in sch["renderedFigures"] if e["figure_id"] == "revenue" and e["role"] == "value")
        assert rev["value"] == 448_000_000.0
        assert rev["delta_pct"] == 30.8
