"""Communication planner — intent × metadata → plan, resolved against real columns."""
from __future__ import annotations

from communication_planner import plan_communication
from intent_engine import parse_communication_intent
from intent_engine.models import CommunicationIntent


def test_density_maps_to_verbosity(meta):
    for d in ("minimal", "medium", "detailed"):
        intent = CommunicationIntent(density=d)
        assert plan_communication(intent, meta).verbosity == d


def test_audience_drives_theme(meta):
    assert plan_communication(CommunicationIntent(audience="investor"), meta).theme == "investor_pitch"
    # DS V3 — the board register is the light Boardroom system (was luxury_corporate).
    assert plan_communication(CommunicationIntent(audience="board"), meta).theme == "boardroom_light"
    assert plan_communication(CommunicationIntent(audience="general"), meta).theme is None


def test_archetype_override_passes_through(meta):
    plan = plan_communication(CommunicationIntent(archetype="risk_alert"), meta)
    assert plan.archetype_override == "risk_alert"
    plan2 = plan_communication(CommunicationIntent(archetype=None), meta)
    assert plan2.archetype_override is None


def test_focus_resolves_to_real_columns(meta):
    # The conftest panel has a 'revenue' measure — "revenue" focus must resolve to it.
    intent = parse_communication_intent("growth deck focused on revenue")
    plan = plan_communication(intent, meta)
    assert "revenue" in [c.lower() for c in plan.focus_columns]


def test_investor_intensity_higher_than_operations(meta):
    inv = plan_communication(CommunicationIntent(audience="investor"), meta).storytelling_intensity
    ops = plan_communication(CommunicationIntent(audience="operations", tone="operational"), meta).storytelling_intensity
    assert inv > ops


def test_user_intent_brief_is_built(meta):
    intent = parse_communication_intent("investor growth presentation focused on profitability")
    plan = plan_communication(intent, meta)
    assert "investor" in plan.user_intent.lower()
    assert "profitability" in plan.user_intent.lower()
    assert plan.rationale  # non-empty "why" lines


def test_end_to_end_flagship(meta):
    intent = parse_communication_intent(
        "Create an investor-ready growth presentation focused on profitability efficiency and APAC expansion."
    )
    plan = plan_communication(intent, meta)
    assert plan.surface == "presentation"
    assert plan.archetype_override == "growth_story"
    assert plan.theme == "investor_pitch"
    assert plan.verbosity == "medium"
