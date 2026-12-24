"""Surface planner — intent × plan → design language (deterministic)."""
from __future__ import annotations

from communication_planner import plan_communication
from intent_engine import parse_communication_intent
from intent_engine.models import CommunicationIntent
from surface_planner import plan_surface


def _design(prompt: str, meta):
    intent = parse_communication_intent(prompt)
    plan = plan_communication(intent, meta)
    return intent, plan, plan_surface(intent, plan, meta)


def test_investor_growth_is_cinematic(meta):
    _, _, d = _design("investor-ready growth presentation focused on profitability", meta)
    assert d.surface == "presentation"
    # high storytelling intensity + executive tone → cinematic keynote register
    assert d.style_mode == "keynote"
    assert d.accent_grade == "emerald"      # growth_story accent
    assert d.cinematic_boost > 0
    assert d.font_preset == "bold"
    assert d.design_name


def test_operations_dashboard_is_dense(meta):
    _, _, d = _design("operational ops dashboard focused on supply chain", meta)
    assert d.surface == "dashboard"
    assert d.visual_mode == "operational"
    assert d.story_overlays is False        # operational tone drops editorial overlays


def test_risk_accent_is_urgent(meta):
    _, _, d = _design("risk briefing deck about declining revenue", meta)
    assert d.accent_grade == "rose"         # risk_alert accent


def test_analytical_tone_forces_consulting_and_analytical(meta):
    _, _, dp = _design("a detailed analytical presentation", meta)
    assert dp.style_mode == "consulting"
    _, _, dd = _design("a detailed analytical dashboard", meta)
    assert dd.visual_mode == "analytical"


def test_density_drives_dashboard_boost(meta):
    _, _, minimal = _design("compact executive dashboard", meta)
    _, _, detailed = _design("detailed executive dashboard", meta)
    assert minimal.density_boost > detailed.density_boost


def test_accent_hex_resolves(meta):
    _, _, d = _design("investor growth deck", meta)
    assert d.accent_hex.startswith("#") and len(d.accent_hex) == 7
