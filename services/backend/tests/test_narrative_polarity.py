"""
Narrative polarity guard tests (Phase 22, slice 7).

Proves story framing matches the underlying signals: positive-dominant findings frame as
growth (never risk), negative-dominant frame as risk, balanced frame as a transition, and
*metric importance* decides dominance — a Revenue decline outweighs a Quantity increase.
Includes the Northwind regression (near-flat data must read as steady, not risk).
"""
from __future__ import annotations

from data_connectors import ConnectionConfig, SourceKind
from narrative_polarity import Polarity, classify_polarity
from schema_assembler.narrative_planner import Finding, select_archetype


def _f(column, severity, score, mag, kind="kpi_move", signal_type=None, title=None):
    return Finding(kind=kind, column=column, title=title or f"{column} {severity}",
                   detail="", severity=severity, score=score, magnitude_pct=mag,
                   signal_type=signal_type)


def test_positive_growth_frames_as_growth():
    findings = [_f("Revenue", "positive", 90, 22), _f("Orders", "positive", 70, 15)]
    a = classify_polarity(findings)
    assert a.polarity is Polarity.POSITIVE
    assert select_archetype(findings, None).id == "growth_story"
    assert not a.allows_risk_framing()


def test_negative_decline_frames_as_risk():
    findings = [_f("Revenue", "negative", 90, -22), _f("Margin %", "negative", 70, -14)]
    a = classify_polarity(findings)
    assert a.polarity is Polarity.NEGATIVE
    assert select_archetype(findings, None).id == "risk_alert"


def test_mixed_signals_frame_as_transition():
    findings = [_f("Revenue", "positive", 85, 20), _f("Margin %", "negative", 80, -18)]
    a = classify_polarity(findings)
    assert a.polarity is Polarity.MIXED
    assert select_archetype(findings, None).id == "turnaround"


def test_importance_weighting_revenue_decline_outweighs_quantity_rise():
    """The spec invariant: a high-importance Revenue decline beats a low-importance Quantity rise."""
    findings = [_f("Revenue", "negative", 95, -18),   # high score (importance-weighted)
                _f("Quantity", "positive", 45, 12)]   # low score
    a = classify_polarity(findings)
    assert a.polarity is Polarity.NEGATIVE
    # And a positive Quantity blip can NOT make this a growth story.
    assert select_archetype(findings, None).id == "risk_alert"


def test_positive_trend_never_framed_risk_off_a_noisy_negative():
    """A dominant positive Revenue trend isn't overridden by one lower-priority negative."""
    findings = [_f("Revenue", "positive", 95, 25), _f("Freight", "warning", 40, -30)]
    a = classify_polarity(findings)
    assert a.polarity is Polarity.POSITIVE
    assert select_archetype(findings, None).id in ("growth_story", "opportunity")
    assert not a.allows_risk_framing()


def test_neutral_when_no_material_movement():
    findings = [_f("Revenue", "info", 30, 0.3), _f("Quantity", "info", 20, -0.5)]
    a = classify_polarity(findings)
    assert a.polarity is Polarity.NEUTRAL
    assert select_archetype(findings, None).id == "steady_state"


def test_explainability_fields():
    findings = [_f("Revenue", "negative", 90, -20, title="Revenue down 20% YoY")]
    a = classify_polarity(findings)
    assert "Revenue down 20% YoY" in a.dominant_signals
    assert a.narrative_reason and a.negative_weight > 0


def test_northwind_nearflat_is_not_risk():
    """Regression: Northwind's near-flat YoY must not read as a risk alert."""
    import os
    if not os.path.exists("/app/data/northwind.db"):
        return
    from semantic_cognition_adapter import derive_findings
    cfg = ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/northwind.db")
    fb = derive_findings(cfg)
    assert fb.archetype != "risk_alert"
    assert fb.polarity is not None
