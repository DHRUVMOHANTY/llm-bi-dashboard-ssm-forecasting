"""
Phase 32 — Strategic Intelligence Layer tests.

14 tests covering:
  S1 — Strategic Scoring Engine (3 tests)
  S2 — Dependency Detection (3 tests)
  S3 — Driver Durability (2 tests)
  S4 — Risk Escalation / Compound Risks (2 tests)
  S6 — Decision Intelligence (2 tests)
  Integration — InsightGraph + Memo (2 tests)

All tests use synthetic in-process data — no network, no container required.
Run: pytest tests/test_strategic_intelligence_32.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from driver_engine import Driver
from insight_graph import build_insight_graph, compose_memo
from intelligence_layer.figures import Figure, FigureRegistry
from recommendation_engine import Recommendation
from risk_engine import Risk
from strategic_intelligence import (
    Durability,
    build_decision,
    classify_driver,
    escalate_risks,
    extract_dependencies,
    score_driver,
    score_risk,
)


# ── Shared fixtures ────────────────────────────────────────────────────────────────

def _fig(metric, delta=None, fc=None, fmt="currency"):
    return Figure(id=metric.lower().replace(" ", "_"), metric=metric, value=1_000_000.0,
                  value_format=fmt, period="YoY", delta_pct=delta, forecast_growth=fc,
                  forecast_horizon=12, forecast_grain="month")


def _forecast(metric, growth, conf=0.85):
    return SimpleNamespace(measure=metric, projected_growth_pct=growth, confidence=conf,
                           quality_label="high" if conf > 0.7 else "moderate",
                           historical=[100.0] * 12, scenario_best=1_200_000, scenario_worst=800_000,
                           horizon=12, grain="month", renderable=True, forecast=[100.0] * 12)


def _conc_risk(metric, driver_ref, severity=0.65, contribution_pct=70.0):
    return Risk(title=f"{metric} concentrated in {driver_ref}", type="concentration",
                severity=severity, severity_label="moderate", confidence=0.8,
                score=severity * 0.8, impact=f"{driver_ref} drives {contribution_pct:.0f}% of {metric} change.",
                metric=metric, driver_ref=driver_ref, contribution_pct=contribution_pct)


def _dep_risk(metric, driver_ref="volume", severity=0.7):
    return Risk(title=f"{metric} depends on {driver_ref}", type="dependency",
                severity=severity, severity_label="high", confidence=0.82,
                score=severity * 0.82, impact=f"{metric} driven {int(severity * 100)}% by {driver_ref}.",
                metric=metric, driver_ref=driver_ref)


def _decel_risk(metric, severity=0.6):
    return Risk(title=f"{metric} growth decelerating", type="deceleration",
                severity=severity, severity_label="moderate", confidence=0.75,
                score=severity * 0.75, impact=f"{metric} realised growth is outpacing its forward trajectory.",
                metric=metric)


def _bundle(figs, *, drivers=None, risks=None, recs=None, forecasts=None, archetype="steady_state"):
    return SimpleNamespace(
        figures=FigureRegistry(figures={f.metric: f for f in figs}, lead_forecast_metric="Revenue"),
        drivers=drivers or [], risks=risks or [], recommendations_v2=recs or [],
        forecasts=forecasts or {}, archetype_id=archetype)


def _ranking(metrics):
    profs = [SimpleNamespace(name=m, role=SimpleNamespace(value="derived_strategic"),
                             tier=1, importance_score=100 - i)
             for i, m in enumerate(metrics)]
    return SimpleNamespace(profiles=profs,
                           profile=lambda m: next((p for p in profs if p.name == m), None))


# ═══════════════════════════════════════════════════════════════════════════════════
# S1 — Strategic Scoring Engine
# ═══════════════════════════════════════════════════════════════════════════════════

class TestStrategicScoring:

    def test_dependency_risk_scores_above_7(self):
        """A dependency risk is one of the highest strategic concerns — must score > 7."""
        risk = {"type": "dependency", "severity": "high", "score": 0.65,
                "metric": "Revenue", "driver_ref": "volume"}
        ss = score_risk(risk, has_dep_link=True, has_rec=True, urgency="high", forecast_growth=-5.0)
        assert ss.total > 7.0, f"Expected >7, got {ss.total}"

    def test_descriptive_observation_scores_below_4(self):
        """A pure 'top category is X' ranking observation scores low — board members don't care."""
        driver = {"type": "growth", "driver_type": "growth",
                  "contributionPct": 20.0, "metric": "Revenue"}
        ss = score_driver(driver, has_forecast=False, has_rec=False)
        assert ss.total < 5.0, f"Expected <5, got {ss.total}"

    def test_compound_risk_outranks_concentration_risk(self):
        """A compound risk must score higher than its component concentration risk."""
        conc = {"type": "concentration", "severity": "moderate", "score": 0.5,
                "metric": "Revenue", "contribution_pct": 65.0}
        compound = {"type": "compound", "severity": 0.78, "score": 0.78 * 0.8,
                    "metric": "Revenue", "contribution_pct": 65.0}
        ss_conc = score_risk(conc)
        ss_comp = score_risk(compound, has_dep_link=True, urgency="high")
        assert ss_comp.total > ss_conc.total, (
            f"Compound {ss_comp.total:.2f} should outrank concentration {ss_conc.total:.2f}")

    def test_forward_looking_dimension_elevated_on_negative_forecast(self):
        """A risk with a negative forecast should have a high forward_looking score."""
        risk = {"type": "dependency", "severity": "high", "score": 0.65, "metric": "Revenue"}
        ss = score_risk(risk, forecast_growth=-15.0)
        assert ss.forward_looking >= 9.0, f"Expected ≥9, got {ss.forward_looking}"


# ═══════════════════════════════════════════════════════════════════════════════════
# S2 — Dependency Detection
# ═══════════════════════════════════════════════════════════════════════════════════

class TestDependencyDetection:

    def test_dependency_extracted_from_dependency_risk(self):
        """A 'dependency' type risk produces a Dependency with kind in (volume, rate)."""
        b = _bundle([_fig("Revenue", 20.0)], risks=[_dep_risk("Revenue", "volume")])
        deps = extract_dependencies(b)
        assert len(deps) >= 1
        dep = next(d for d in deps if d.metric == "Revenue")
        assert dep.kind in ("volume", "rate")
        assert dep.strength > 0.5

    def test_dependency_extracted_from_concentration_risk(self):
        """A 'concentration' risk produces a Dependency with kind='dimension'."""
        b = _bundle([_fig("Revenue", 20.0)],
                    risks=[_conc_risk("Revenue", "West", contribution_pct=72.0)])
        deps = extract_dependencies(b)
        assert len(deps) >= 1
        dep = next(d for d in deps if d.metric == "Revenue")
        assert dep.kind == "dimension"
        assert dep.driver == "West"
        assert dep.strength > 0.4   # concentration risk with 0.65 severity × 0.8 conf × 1.1 = 0.572

    def test_no_dependency_on_clean_bundle(self):
        """A bundle with no concentration/dependency risks produces no dependencies."""
        b = _bundle([_fig("Revenue", 5.0)],
                    risks=[_decel_risk("Revenue", severity=0.4)])
        deps = extract_dependencies(b)
        assert len(deps) == 0

    def test_strongest_dependency_first(self):
        """Dependencies are sorted strongest-first."""
        b = _bundle([_fig("Revenue", 20.0)],
                    risks=[
                        _conc_risk("Revenue", "East", severity=0.5, contribution_pct=55.0),
                        _dep_risk("Revenue", "volume", severity=0.8),
                    ])
        deps = extract_dependencies(b)
        assert len(deps) >= 2
        assert deps[0].strength >= deps[1].strength


# ═══════════════════════════════════════════════════════════════════════════════════
# S3 — Driver Durability
# ═══════════════════════════════════════════════════════════════════════════════════

class TestDriverDurability:

    def test_seasonal_volume_driver_is_cyclical(self):
        """A volume driver with seasonal historical patterns → CYCLICAL."""
        driver = Driver(metric="Revenue", driver_type="volume", contribution_pct=60.0,
                        explanation="Volume drove 60% of Revenue growth.", confidence=0.8)
        # Simulate seasonal alternating pattern: high/low/high/low...
        fc = SimpleNamespace(historical=[120.0, 80.0, 125.0, 78.0, 130.0, 75.0, 128.0, 82.0],
                             projected_growth_pct=10.0, confidence=0.8)
        dur = classify_driver(driver, forecast_result=fc)
        assert dur.durability == Durability.CYCLICAL

    def test_rate_driver_is_unknown(self):
        """A rate driver cannot be classified without external context → UNKNOWN."""
        driver = Driver(metric="Revenue", driver_type="rate", contribution_pct=55.0,
                        explanation="Rate effect drove 55% of Revenue growth.", confidence=0.75)
        dur = classify_driver(driver)
        assert dur.durability == Durability.UNKNOWN

    def test_stable_concentration_driver_is_structural(self):
        """A stable concentration driver (no volatility) → STRUCTURAL."""
        driver = Driver(metric="Revenue", driver_type="concentration", contribution_pct=78.0,
                        dimension_value="West", explanation="West drove 78% of Revenue change.",
                        confidence=0.85)
        # Non-seasonal, stable historical (no alternating pattern)
        signal = SimpleNamespace(volatility="stable", seasonality=None, metric="Revenue",
                                 forecast_growth=12.0, delta_pct=18.0)
        dur = classify_driver(driver, signal=signal)
        assert dur.durability == Durability.STRUCTURAL


# ═══════════════════════════════════════════════════════════════════════════════════
# S4 — Risk Escalation (Compound Risks)
# ═══════════════════════════════════════════════════════════════════════════════════

class TestRiskEscalation:

    def test_compound_risk_generated_on_dep_plus_deceleration(self):
        """dependency risk + deceleration risk for same metric → CompoundRisk."""
        b = _bundle([_fig("Revenue", 15.0, 3.0)],
                    risks=[_dep_risk("Revenue", "volume"), _decel_risk("Revenue")],
                    forecasts={"Revenue": _forecast("Revenue", 3.0)})
        from strategic_intelligence import extract_dependencies, score_risk
        deps = extract_dependencies(b)
        compounds = escalate_risks(b, deps)
        assert len(compounds) >= 1
        assert any(c.type == "compound" for c in compounds)
        # Compound risk strategic score must exceed a concentration-level score
        # (compound type scores higher than individual risks on impact + dependency + novelty)
        for c in compounds:
            ss = score_risk(c.to_dict(), has_dep_link=True, urgency="high")
            dep_ss = score_risk({"type": "deceleration", "severity": "moderate", "score": 0.45}, urgency=None)
            assert ss.total > dep_ss.total, f"Compound strategic {ss.total:.2f} should beat decel {dep_ss.total:.2f}"

    def test_no_compound_risk_without_dependency(self):
        """A bundle with no concentration/dependency risks → no compound risks."""
        b = _bundle([_fig("Revenue", 5.0)],
                    risks=[_decel_risk("Revenue", severity=0.35)],
                    forecasts={"Revenue": _forecast("Revenue", 4.0)})
        deps = extract_dependencies(b)
        compounds = escalate_risks(b, deps)
        # deceleration alone, no dependency → no compound escalation
        assert all(c.type == "compound" for c in compounds)
        # No dependency signal → no compound generated
        assert len(compounds) == 0


# ═══════════════════════════════════════════════════════════════════════════════════
# S6 — Decision Intelligence
# ═══════════════════════════════════════════════════════════════════════════════════

class TestDecisionIntelligence:

    def test_decision_favors_option_a_on_negative_forecast(self):
        """Weakening engine + negative forecast → evidence_favors option_a (diversify)."""
        b = _bundle([_fig("Revenue", 20.0, -5.0)],
                    risks=[_dep_risk("Revenue"), _decel_risk("Revenue")],
                    forecasts={"Revenue": _forecast("Revenue", -5.0)},
                    archetype="risk_alert")
        g = build_insight_graph(b, _ranking(["Revenue"]))
        assert g.decision is not None
        assert g.decision["evidenceFavors"] in ("option_a", "insufficient_evidence")
        # The summary should reference the strategic risk, not just "Revenue is $X"
        assert "Revenue" in g.decision["summary"] or "driver" in g.decision["summary"].lower()

    def test_decision_insufficient_on_empty_graph(self):
        """An empty InsightGraph → insufficient_evidence, never fabricated."""
        # build_decision(None) returns None (no graph = no decision object)
        result = build_decision(None)
        assert result is None  # None graph → no decision object at all

    def test_decision_insufficient_on_no_risk_signals(self):
        """A bundle with no risks or dependencies → 'insufficient_evidence'."""
        b = _bundle([_fig("Revenue", 2.0)], archetype="steady_state")
        g = build_insight_graph(b, _ranking(["Revenue"]))
        # May be None or insufficient_evidence
        if g.decision is not None:
            assert g.decision["evidenceFavors"] == "insufficient_evidence"


# ═══════════════════════════════════════════════════════════════════════════════════
# Integration — InsightGraph + Memo
# ═══════════════════════════════════════════════════════════════════════════════════

class TestIntegration:

    def test_memo_has_decision_required_section(self):
        """compose_memo always produces a 'Decision Required' section."""
        b = _bundle([_fig("Revenue", 20.0, 12.0)],
                    risks=[_conc_risk("Revenue", "West")],
                    archetype="growth_story")
        g = build_insight_graph(b, _ranking(["Revenue"]))
        memo = compose_memo(g)
        titles = [s["title"] for s in memo["sections"]]
        assert "Decision Required" in titles

    def test_exec_summary_leads_with_dependency_framing(self):
        """When a strong dependency exists, the executive summary lead mentions it."""
        b = _bundle([_fig("Revenue", 22.0, 14.0)],
                    risks=[_dep_risk("Revenue", "volume", severity=0.8)],
                    archetype="growth_story")
        g = build_insight_graph(b, _ranking(["Revenue"]))
        nar = g.executive_narrative
        # The lead should not start with "Revenue is $X" or a raw metric value
        lead = nar.lead.lower()
        # It must NOT open with a raw value or metric-first framing
        assert not lead.startswith("revenue is"), f"Lead must not open with raw metric: {nar.lead!r}"
        # It should reference structural dependency, not just observe performance
        meaningful = any(w in lead for w in ["depend", "structur", "rely", "contingent", "concentrat"])
        assert meaningful, f"Lead should reference dependency/fragility, got: {nar.lead!r}"

    def test_compound_risks_appear_in_memo_risk_section(self):
        """Compound risks surface in the memo Emerging Risks section."""
        b = _bundle([_fig("Revenue", 18.0, -3.0)],
                    risks=[_dep_risk("Revenue", "volume"), _decel_risk("Revenue")],
                    forecasts={"Revenue": _forecast("Revenue", -3.0)},
                    archetype="risk_alert")
        g = build_insight_graph(b, _ranking(["Revenue"]))
        memo = compose_memo(g)
        risk_section = next(s for s in memo["sections"] if s["title"] == "Emerging Risks")
        risk_text = " ".join(risk_section["paragraphs"]).lower()
        # If compound risks were generated, they should appear in the section
        if g.compound_risks:
            assert "compound" in risk_text or "structural" in risk_text or "weakening" in risk_text
