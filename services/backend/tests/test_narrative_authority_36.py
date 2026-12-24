"""
Phase 36 — Executive Narrative Unification.

One business → one archetype → one headline → one decision across dashboard, presentation
and memo. The central guarantee (36.6): a flat business is narrated as strategic_stagnation,
never turnaround/risk, no matter what a legacy archetype path proposed.
"""
from __future__ import annotations

from executive_narrative import (
    build_narrative_authority, apply_narrative_authority, audit_narrative, is_allowed,
    STRATEGIC_STAGNATION, GROWTH_CONCENTRATION, CONTROLLED_DECLINE, MIXED_PICTURE,
)
from entity_intelligence.models import (
    EntityRootCause, GrowthStasisFinding, RootCauseChain, EntityCause,
    AttributionResult, MemberChange, EntityOpportunity,
)


def _stasis_rc():
    return EntityRootCause(
        metric="Revenue",
        stasis=GrowthStasisFinding(5, 466.0, 0.03, 0.2, True,
                                   "Revenue flat for 5 periods; no durable growth engine.", 0.72),
        chain=RootCauseChain("flat", [], "plateau", 0.72, True),
        attributions=[AttributionResult("Revenue", "Country", 478, 451, -27, 324, "below_noise",
                                         0.2, [MemberChange("USA", 128, 85, -43, -33.5, 0.13, 1.59,
                                                            "deteriorating")], "noise")],
        opportunities=[EntityOpportunity("fastest_growing", "United Kingdom", "Country",
                                         "UK grew +190% on a material base.", 0.6)])


def _concentrated_decline_rc():
    cause = EntityCause("USA", "Country", "fell 400 (-40%)", "Revenue", "92% of gross", 0.85)
    return EntityRootCause(metric="Revenue", stasis=None,
                           chain=RootCauseChain("Revenue -420", [cause], "USA led", 0.85, True))


# ── 36.1 / 36.6 stasis governance ───────────────────────────────────────────────────

def test_stasis_forces_strategic_stagnation():
    auth = build_narrative_authority(_stasis_rc(), legacy_hint="turnaround")  # legacy said turnaround
    assert auth.archetype == STRATEGIC_STAGNATION
    assert auth.headline == "The Business Is Standing Still"
    assert is_allowed(auth.archetype)
    # 36.6: turnaround/risk are forbidden, and the override is explained
    assert any("strategic_stagnation" in r for r in auth.rationale)


def test_stasis_blocks_risk_alert_hint():
    auth = build_narrative_authority(_stasis_rc(), legacy_hint="risk_alert")
    assert auth.archetype == STRATEGIC_STAGNATION
    assert auth.legacy_archetype == "steady_state"   # maps back for renderers


def test_concentrated_decline_is_controlled_decline():
    auth = build_narrative_authority(_concentrated_decline_rc(), legacy_hint=None)
    assert auth.archetype == CONTROLLED_DECLINE
    assert "USA" not in auth.headline or auth.headline  # headline is meaningful, not generic
    assert auth.headline not in ("Revenue Analysis", "Risk Summary")


# ── 36.5 canonical decision ─────────────────────────────────────────────────────────

def test_stasis_decision_is_a_new_initiative():
    # v1.2 Task 2/7: "Build a new growth engine" was hardcoded SaaS/startup jargon fired for
    # every domain (found live on an HR dataset) — replaced with domain-aware phrasing. Without
    # a resolved domain (no adapter here) it falls back to a metric-named, still-concrete phrase.
    auth = build_narrative_authority(_stasis_rc())
    assert auth.decision.chosen == "A"
    assert "growth engine" not in auth.decision.option_a.lower()
    assert "launch" in auth.decision.option_a.lower()
    assert "no organic growth" in auth.decision.reason.lower()


# ── 36.3 / 36.4 surface synchronization + audit ─────────────────────────────────────

def test_all_surfaces_share_one_narrative():
    auth = build_narrative_authority(_stasis_rc(), legacy_hint="turnaround")
    by_kind = {
        "dashboard": {"executiveSummary": {"summary": "Profit up. Risk posture."}, "archetype": "risk_alert"},
        "presentation": {"slides": [{"type": "hero", "title": "Report", "subtitle": "Turnaround Analysis"}]},
        "memo": {"title": "A Mixed Picture", "summary": ""},
    }
    apply_narrative_authority(by_kind, auth)
    # 36.3 — same headline on every surface
    heads = {s["narrativeAuthority"]["headline"] for s in by_kind.values()}
    assert heads == {"The Business Is Standing Still"}
    # rendered surfaces updated
    assert by_kind["memo"]["title"] == "The Business Is Standing Still"
    assert by_kind["presentation"]["slides"][0]["subtitle"] == "The Business Is Standing Still"
    assert by_kind["dashboard"]["executiveSummary"]["headline"] == "The Business Is Standing Still"
    # legacy archetype field unified too (no more risk_alert vs turnaround)
    assert {s["archetype"] for s in by_kind.values()} == {"steady_state"}
    # 36.4 — audit passes
    report = audit_narrative(by_kind)
    assert report.narrative_consistency_score == 100
    assert report.passed and report.archetype_consistent and report.headline_consistent


def test_audit_catches_a_divergent_surface():
    by_kind = {
        "dashboard": {"narrativeAuthority": {"archetype": "strategic_stagnation",
                      "headline": "The Business Is Standing Still", "decision": {"chosen": "A"},
                      "rootCauseSummary": "flat"}},
        "memo": {"narrativeAuthority": {"archetype": "turnaround_required",
                 "headline": "A Turnaround Is Required", "decision": {"chosen": "A"},
                 "rootCauseSummary": "flat"}},
    }
    report = audit_narrative(by_kind)
    assert not report.archetype_consistent
    assert report.narrative_consistency_score < 95


# ── real Chinook end-to-end (the success criterion) ─────────────────────────────────

def test_chinook_one_narrative_across_surfaces():
    from data_connectors.models import ConnectionConfig
    from entity_intelligence import analyze_root_cause
    cfg = ConnectionConfig(kind="sqlite", database="/app/data/chinook.db")
    rc = analyze_root_cause(cfg, "Revenue")
    auth = build_narrative_authority(rc, legacy_hint="risk_alert")
    assert auth.archetype == STRATEGIC_STAGNATION
    assert auth.headline == "The Business Is Standing Still"
    by_kind = {"dashboard": {"executiveSummary": {"summary": ""}},
               "presentation": {"slides": [{"type": "hero", "title": "R", "subtitle": "Turnaround"}]},
               "memo": {"title": "A Mixed Picture", "summary": ""}}
    apply_narrative_authority(by_kind, auth)
    report = audit_narrative(by_kind)
    assert report.narrative_consistency_score == 100
    # no crisis / turnaround language on the hero
    assert "turnaround" not in by_kind["presentation"]["slides"][0]["subtitle"].lower()
