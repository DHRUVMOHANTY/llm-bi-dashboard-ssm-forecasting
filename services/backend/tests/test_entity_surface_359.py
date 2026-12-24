"""
Phase 35.8 / 35.9 — Entity Root Cause surface integration.

Proves the intelligence reaches the surfaces AND the legacy metric-level phrases cannot
survive: every banned phrase ("Volume drove 100%", "Build secondary drivers", …) is
scrubbed, and when no reliable cause exists the surface says so rather than inventing one.
"""
from __future__ import annotations

from entity_intelligence import (
    primary_case, root_cause_statements, executive_position,
    inject_memo, inject_presentation, scrub_schema, BANNED_SUBSTRINGS,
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
        chain=RootCauseChain("flat", [], "plateau not decline", 0.72, True),
        opportunities=[EntityOpportunity("fastest_growing", "United Kingdom", "Country",
                                         "United Kingdom grew +190% (10→29) on a material base.", 0.6)],
        recommendations=["The priority is building a durable growth engine; largest base USA."],
    )


def _concentrated_rc():
    cause = EntityCause("USA", "Country", "fell 400 (-40%)", "Revenue",
                        "92% of gross movement", 0.85)
    return EntityRootCause(metric="Revenue", stasis=None,
                           chain=RootCauseChain("Revenue moved -420", [cause], "USA led", 0.85, True))


def _below_noise_rc():
    a = AttributionResult("Revenue", "Country", 478, 451, -27, 324, "below_noise", 0.2,
                          [MemberChange("USA", 128, 85, -43, -33.5, 0.13, 1.59, "deteriorating")],
                          "within normal variation")
    return EntityRootCause(metric="Revenue", stasis=None,
                           chain=RootCauseChain("not attributable", [], "diffuse", 0.3, False),
                           attributions=[a])


# ── case mapping ────────────────────────────────────────────────────────────────────

def test_stasis_drives_the_narrative():
    rc = _stasis_rc()
    assert primary_case(rc) == "stasis"
    stmts = " ".join(root_cause_statements(rc)).lower()
    assert "standing still" in stmts and "creating growth" in stmts
    assert "growth engine" in executive_position(rc).lower()


def test_concentrated_names_the_entity():
    rc = _concentrated_rc()
    assert primary_case(rc) == "concentrated"
    assert "USA" in " ".join(root_cause_statements(rc))


def test_no_reliable_cause_is_stated_explicitly():
    rc = _below_noise_rc()
    assert primary_case(rc) == "below_noise"
    assert "no statistically reliable root cause" in " ".join(root_cause_statements(rc)).lower()


# ── scrub + injection ────────────────────────────────────────────────────────────────

def test_scrub_removes_banned_phrases():
    schema = {"sections": [{"title": "Key Drivers", "paragraphs": [
        "Revenue declined because volume declined. Volume drove 100% of the change.",
        "USA remained the largest market."]}]}
    scrub_schema(schema)
    blob = str(schema).lower()
    assert not any(b in blob for b in BANNED_SUBSTRINGS)
    assert "largest market" in blob       # legitimate sentence preserved


def test_inject_memo_replaces_sections_and_scrubs():
    rc = _stasis_rc()
    memo = {"summary": "Revenue declined because volume declined.",
            "sections": [
                {"title": "Executive Summary", "paragraphs": ["old"]},
                {"title": "Key Drivers", "paragraphs": ["Volume drove 100% of the change."]},
                {"title": "Growth Opportunities", "paragraphs": ["Build secondary drivers."]},
                {"title": "Strategic Recommendations", "paragraphs": ["Investigate what powered it."]},
                {"title": "Decision Required", "paragraphs": ["old"]},
            ]}
    inject_memo(memo, rc)
    blob = str(memo).lower()
    assert not any(b in blob for b in BANNED_SUBSTRINGS)         # 35.9.7
    assert "growth engine" in blob                              # stasis narrative present
    assert "united kingdom" in blob                            # entity opportunity present
    assert memo.get("entityRootCause")                         # intelligence stamped


def test_inject_presentation_adds_root_cause_slide_and_scrubs():
    rc = _stasis_rc()
    pres = {"slides": [
        {"type": "hero", "title": "Report", "subtitle": "x"},
        {"type": "insight", "title": "Drivers", "text": "Volume drove 100% of the change."},
    ], "recommendations": [{"title": "x", "detail": "Build secondary revenue drivers."}]}
    inject_presentation(pres, rc)
    blob = str(pres).lower()
    assert not any(b in blob for b in BANNED_SUBSTRINGS)
    assert any(s.get("id") == "slide_entity_root_cause" for s in pres["slides"])
    assert pres["slides"][0]["type"] == "hero"                 # hero stays first


# ── real Chinook end-to-end ───────────────────────────────────────────────────────────

def test_chinook_end_to_end_honest_narrative():
    from data_connectors.models import ConnectionConfig
    from entity_intelligence import analyze_root_cause
    cfg = ConnectionConfig(kind="sqlite", database="/app/data/chinook.db")
    rc = analyze_root_cause(cfg, "Revenue")
    memo = {"summary": "Revenue declined because volume declined.",
            "sections": [{"title": "Key Drivers",
                          "paragraphs": ["Volume drove 100% of the change."]}]}
    inject_memo(memo, rc, "Revenue")
    blob = str(memo).lower()
    assert not any(b in blob for b in BANNED_SUBSTRINGS)
    # Chinook is stasis → the memo must say so, not fabricate a cause
    assert "stasis" in blob or "moved within recent ranges" in blob or "standing still" in blob
