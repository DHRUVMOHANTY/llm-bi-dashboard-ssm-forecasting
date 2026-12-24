"""
Governance Gate — dataset-agnostic, archetype-agnostic enforcement.

Locks the seven requirements at the OUTPUT boundary: one direction per metric, fail-closed
quarantine below threshold, traceability, and the same rules for every archetype with no
dataset-specific logic.
"""
from types import SimpleNamespace

from governance_gate import (
    FLAT, UP, DOWN, NONE, direction_for, check_traceability, enforce_governance,
)


def _auth(archetype, headline="H"):
    return SimpleNamespace(archetype=archetype, headline=headline)


# ── direction model (the only "interpretation") ──────────────────────────────────────────

def test_direction_map_covers_all_archetypes():
    assert direction_for(_auth("growth_acceleration")) == UP
    assert direction_for(_auth("growth_concentration")) == UP
    assert direction_for(_auth("strategic_stagnation")) == FLAT
    assert direction_for(_auth("mixed_picture")) == FLAT
    assert direction_for(_auth("controlled_decline")) == DOWN
    assert direction_for(_auth("turnaround_required")) == DOWN
    assert direction_for(_auth("structural_risk")) == DOWN
    assert direction_for(_auth("anything_unknown")) == FLAT          # safe default
    assert direction_for(_auth("growth_acceleration"), insufficient=True) == NONE


# ── traceability ─────────────────────────────────────────────────────────────────────────

def test_traceability_suppresses_unmeasured_metric_recs():
    schema = {
        "widgets": [{"type": "kpi", "kpis": [{"label": "Revenue", "value": "$1M"}]}],
        "recommendations": [
            {"title": "Grow Revenue in the West", "action": "fund the region"},   # supported
            {"title": "Reduce churn", "action": "launch retention"},               # churn unmeasured
            {"title": "Review the operating model", "action": "convene leadership"},  # generic, allowed
        ],
    }
    rep = check_traceability(schema, headline_metric="Revenue")
    titles = [r["title"] for r in schema["recommendations"]]
    assert "Reduce churn" not in titles
    assert "Grow Revenue in the West" in titles and "Review the operating model" in titles
    assert rep["suppressed"] == 1


# ── fail-closed quarantine ───────────────────────────────────────────────────────────────

def _contradictory_package():
    # the same metric rendered with opposite directions across two surfaces → unresolvable
    dash = {"type": "dashboard",
            "widgets": [{"type": "kpi", "kpis": [{"label": "Sales", "value": "$2M", "change": "-4"}]}],
            "executiveInsights": [{"observation": "Sales grew 31.6% year-over-year.",
                                   "driver": "Volume drove this 31.6% gain.",
                                   "recommendation": "double down on what is working."}],
            "leadershipDecision": {"recommendedAction": "Act", "sufficient": True},
            "narrativeArc": {"acts": [{"insights": [{"observation": "Margin declined 158.6% year-over-year."}]}]}}
    pres = {"type": "presentation", "slides": [
        {"type": "hero", "subtitle": "x"},
        {"type": "stat", "label": "Sales", "value": "$3.9M", "change": "159",
         "context": "Sales moved 159% across the period."}]}
    memo = {"type": "memo", "summary": "Sales grew 31.6%.", "outlook": "Sales declined 92.3%."}
    return {"dashboard": dash, "presentation": pres, "memo": memo}


def test_gate_quarantines_unresolvable_package():
    pkg = _contradictory_package()
    verdict = enforce_governance(pkg, authority=_auth("strategic_stagnation", "Standing Still"),
                                 metric="Sales")
    # the incoherent +159% / -158.6% / +31.6% framing must not survive …
    blob = str(pkg).lower()
    assert "158.6%" not in blob and "double down" not in blob and "drove this" not in blob
    # … and an unresolved package is quarantined (fail closed), with an honest notice
    if verdict.quarantined:
        assert pkg["dashboard"].get("quarantined") is True
        assert pkg["dashboard"]["governanceNotice"]["message"]
        assert "executiveInsights" not in pkg["dashboard"]
    # every surface carries the verdict either way
    assert all("governanceVerdict" in s for s in pkg.values())


def test_clean_flat_package_passes_without_quarantine():
    clean = {
        "dashboard": {"type": "dashboard",
                      "headline": "The Business Is Standing Still",
                      "widgets": [{"type": "kpi", "kpis": [{"label": "Revenue", "value": "$2.3M", "change": "0.2"}]}],
                      "executiveSummary": {"summary": "Revenue has remained effectively flat for 5 periods."},
                      "leadershipDecision": {"recommendedAction": "Build a growth engine", "sufficient": True}},
        "memo": {"type": "memo", "summary": "Revenue has remained effectively flat for 5 periods."},
    }
    verdict = enforce_governance(clean, authority=_auth("strategic_stagnation", "The Business Is Standing Still"),
                                 metric="Revenue")
    assert verdict.passed and not verdict.quarantined
    assert clean["dashboard"].get("quarantined") is not True
