"""Intent engine — deterministic prompt → CommunicationIntent."""
from __future__ import annotations

from intent_engine import parse_communication_intent
from intent_engine.models import ARCHETYPES, AUDIENCES, DENSITIES, SURFACES


def test_flagship_investor_growth_prompt():
    i = parse_communication_intent(
        "Create an investor-ready growth presentation focused on profitability efficiency and APAC expansion."
    )
    assert i.surface == "presentation"
    assert i.audience == "investor"
    assert i.archetype == "growth_story"
    assert i.tone == "executive"
    # focus picks up domain nouns + the "focused on" clause
    assert "profitability" in i.focus
    assert "efficiency" in i.focus
    assert "apac" in i.focus
    assert i.risk_growth == "growth"
    # every non-default field is explained
    assert "audience" in i.matched and "archetype" in i.matched
    assert i.confidence > 0.5


def test_operations_risk_dashboard_prompt():
    i = parse_communication_intent(
        "Build an executive operations dashboard focused on supply chain risks and forecasting."
    )
    assert i.surface == "dashboard"
    # operations keyword present alongside executive — operations audience wins (listed earlier)
    assert i.audience in ("operations", "executive")
    assert i.archetype == "risk_alert"
    assert i.risk_growth == "risk"
    assert any("supply chain" in f or "forecast" in f for f in i.focus)


def test_density_signals():
    assert parse_communication_intent("a compact one-pager snapshot").density == "minimal"
    assert parse_communication_intent("a comprehensive in-depth analysis").density == "detailed"
    assert parse_communication_intent("a normal deck").density == "medium"  # default


def test_compact_board_quarterly():
    i = parse_communication_intent("Compact executive finance dashboard for quarterly board review")
    assert i.surface == "dashboard"
    assert i.density == "minimal"
    assert i.time_framing == "quarterly"
    assert i.audience in ("board", "executive", "operations")  # board review present


def test_bare_prompt_defaults_are_sensible():
    i = parse_communication_intent("make something")
    assert i.surface == "presentation"
    assert i.audience == "general"
    assert i.archetype is None          # let the data decide
    assert i.tone == "executive"
    assert i.density == "medium"
    assert i.focus == []
    assert i.confidence == 0.0


def test_emits_only_valid_enums():
    for p in ["risk turnaround recovery deck", "stable steady review", "opportunity upside scan",
              "investor pitch", "operational ops panel"]:
        i = parse_communication_intent(p)
        assert i.surface in SURFACES
        assert i.audience in AUDIENCES
        assert i.archetype is None or i.archetype in ARCHETYPES
        assert i.density in DENSITIES


def test_empty_prompt_does_not_crash():
    i = parse_communication_intent("")
    assert i.surface == "presentation"
    assert i.matched == {}
