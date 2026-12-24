"""
Phase 62B — Executive Slide Composer.

Phase 62B is a PRESENTATION COMPOSITION phase: no new reasoning, no new backend engine. The one
backend touch is `entity_intelligence.surface_adapter.root_cause_slide`, which now tags its slide
`type: "rootCause"` (was `"insight"`) and passes through the SAME already-computed EntityRootCause
object so the frontend can compose a case-aware layout instead of a plain text grid. These tests
pin that the change is additive (old fields survive), honest (the exposed object is exactly
`rc.to_dict()`, byte-for-byte), and case-correct.

The rest of Phase 62B (business-implication/recommendation panels, distribution contributor
stats, section-divider composition) reads fields the backend already stamps elsewhere
(`insight_graph.enrich_slides`'s `narrative` contract, `_act_section_slide`'s drivers/forecast/
recommendations) — those are exercised by their own existing test suites
(test_presentation_integrity_31_3.py, test_phase26_s5/s6) and are unchanged here.
"""
from __future__ import annotations

from entity_intelligence import primary_case
from entity_intelligence.surface_adapter import root_cause_slide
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
                                         "United Kingdom grew +190% (10->29) on a material base.", 0.6)],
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


# ── the slide's own type + shape ────────────────────────────────────────────────────

def test_root_cause_slide_is_dedicated_type():
    slide = root_cause_slide(_stasis_rc())
    assert slide["type"] == "rootCause"          # Phase 62B: was "insight"
    assert slide["id"] == "slide_entity_root_cause"


def test_root_cause_slide_case_matches_primary_case():
    for rc in (_stasis_rc(), _concentrated_rc(), _below_noise_rc()):
        slide = root_cause_slide(rc)
        assert slide["case"] == primary_case(rc)


def test_root_cause_slide_exposes_the_same_object_no_fabrication():
    rc = _concentrated_rc()
    slide = root_cause_slide(rc)
    # The exposed structured object is exactly rc.to_dict() — no new/altered facts.
    assert slide["rootCause"] == rc.to_dict()
    assert slide["rootCause"]["chain"]["causes"][0]["entity"] == "USA"


def test_root_cause_slide_keeps_backcompat_fields():
    # Legacy consumers (InsightSlide fallback, scrub_schema) still find these.
    slide = root_cause_slide(_stasis_rc())
    assert isinstance(slide["insights"], list) and slide["insights"]
    assert isinstance(slide["highlights"], list)
    assert isinstance(slide["text"], str) and slide["text"]
    assert isinstance(slide["statements"], list) and slide["statements"]


def test_root_cause_slide_stasis_has_no_chain_causes():
    # Stasis is a definitive finding, not a "no attribution" case — but it correctly carries
    # an empty causes list (nothing was attributed to a concentrated driver).
    slide = root_cause_slide(_stasis_rc())
    assert slide["case"] == "stasis"
    assert slide["rootCause"]["chain"]["causes"] == []
    assert slide["rootCause"]["stasis"]["is_stasis"] is True


def test_root_cause_slide_below_noise_has_no_reliable_attribution():
    slide = root_cause_slide(_below_noise_rc())
    assert slide["case"] == "below_noise"
    assert slide["rootCause"]["chain"]["causes"] == []
    # the honest verdict text (not a fabricated cause) is still present for back-compat surfaces
    assert "no statistically reliable root cause" in slide["text"].lower()
