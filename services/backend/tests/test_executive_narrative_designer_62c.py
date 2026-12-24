"""
Phase 62C — Executive Narrative Designer.

`insight_graph.slide_intel._narrative_for` is the single narrative engine every slide reads from
(Phase 31.2). This phase adds two ADDITIVE views over the SAME slide-own matched objects — never a
new estimate, never borrowed from another slide:

  * narrative["confidence"]   — the governed confidence behind the matched risk/relationship/
                                 signal/recommendation/forecast, or None when nothing matched.
  * narrative["evidenceList"] — 2-4 of the slide's own supporting sentences, deduplicated against
                                 `implication` so no sentence is ever printed twice on one slide.

Existing keys (`headline`/`evidence`/`implication`/`action`) are untouched — byte-identical.

Run: pytest tests/test_executive_narrative_designer_62c.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

from insight_graph.slide_intel import enrich_slides


def _graph(**kwargs) -> SimpleNamespace:
    base = dict(observations=[], relationships=[], risks=[], recommendations=[], forecasts=[])
    base.update(kwargs)
    return SimpleNamespace(**base)


def test_confidence_absent_when_nothing_matched():
    g = _graph()
    slides = enrich_slides([{"id": "s1", "type": "chart", "metric": "Revenue", "title": "Revenue by Region"}], g)
    nar = slides[0]["narrative"]
    assert nar["confidence"] is None
    assert nar["evidenceList"] == []


def test_confidence_reuses_matched_risk_no_recalculation():
    risk = {"title": "Revenue growth concentrated in West", "type": "concentration", "severity_label": "moderate",
            "impact": "A slowdown in West would materially reduce Revenue.", "timeframe": "next 12 months",
            "confidence": 0.82, "metric": "Revenue"}
    g = _graph(risks=[risk])
    slides = enrich_slides([{"id": "s1", "type": "chart", "metric": "Revenue", "title": "Revenue by Region"}], g)
    nar = slides[0]["narrative"]
    assert nar["confidence"] == 0.82                 # exact pass-through, no recomputation
    assert nar["implication"] == risk["impact"]


def test_evidence_list_never_duplicates_the_implication_sentence():
    # The risk's own `impact` text is used as BOTH the slide's implication AND a candidate
    # evidence-list source (same underlying object) — it must appear in the narrative exactly
    # once, not twice.
    risk = {"title": "Revenue growth concentrated in West", "type": "concentration", "severity_label": "moderate",
            "impact": "A slowdown in West would materially reduce Revenue.", "timeframe": "next 12 months",
            "confidence": 0.82, "metric": "Revenue"}
    g = _graph(risks=[risk])
    slides = enrich_slides([{"id": "s1", "type": "chart", "metric": "Revenue", "title": "Revenue by Region",
                             "summary": "Revenue growth is concentrated in one region."}], g)
    nar = slides[0]["narrative"]
    occurrences = nar["evidenceList"].count(risk["impact"])
    assert occurrences == 0                          # excluded because it equals `implication`
    assert nar["evidence"] in nar["evidenceList"]     # the slide's own summary still leads


def test_evidence_list_gathers_up_to_four_slide_own_signals():
    rel = {"metrics": ["Revenue"], "kind": "monetization", "observation": "Revenue is growing faster than orders.",
           "implication": "Growth is coming from deeper monetization.", "confidence": 0.7}
    sig = {"metric": "Revenue", "behavior": "Revenue is rising steadily.", "confidence": 0.6}
    rec = {"metric": "Revenue", "action": "Expand the monetization program.",
           "rationale": "Monetization is the primary growth lever.", "confidence": 0.75}
    g = _graph(relationships=[rel], observations=[sig], recommendations=[rec])
    slides = enrich_slides([{"id": "s1", "type": "chart", "metric": "Revenue", "title": "Revenue Trend",
                             "summary": "Revenue climbed this period."}], g)
    nar = slides[0]["narrative"]
    assert 2 <= len(nar["evidenceList"]) <= 4
    assert nar["evidence"] == nar["evidenceList"][0]
    assert len(nar["evidenceList"]) == len(set(nar["evidenceList"]))   # no duplicate strings


def test_existing_narrative_keys_are_untouched():
    """Byte-identical requirement: adding confidence/evidenceList must not change headline/
    evidence/implication/action for a slide that already worked before this phase."""
    risk = {"title": "Revenue growth concentrated in West", "type": "concentration", "severity_label": "moderate",
            "impact": "A slowdown in West would materially reduce Revenue.", "timeframe": "next 12 months",
            "confidence": 0.8, "metric": "Revenue"}
    rec = {"metric": "Revenue", "action": "Diversify Revenue beyond West.", "rationale": "West concentration is high.",
           "confidence": 0.8}
    g = _graph(risks=[risk], recommendations=[rec])
    slides = enrich_slides([{"id": "s1", "type": "chart", "metric": "Revenue", "title": "Revenue by Region"}], g)
    nar = slides[0]["narrative"]
    assert "concentrat" in nar["headline"].lower()
    assert nar["implication"] == risk["impact"]
    assert nar["action"] == rec["action"]


def test_hero_and_section_slides_stay_exempt_from_narrative():
    g = _graph()
    slides = enrich_slides([{"id": "hero", "type": "hero", "title": "Deck"},
                            {"id": "sec", "type": "section", "title": "Act 1"}], g)
    assert "narrative" not in slides[0]
    assert "narrative" not in slides[1]
