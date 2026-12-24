"""
Direction-driven legacy-surface reconciliation tests (Phase 39.5, now archetype-agnostic).

The conformance is driven by the canonical DIRECTION of the headline metric (flat | up | down |
none), not by a stasis flag. The same code must clean a flat business, keep growth framing on a
growth business, keep decline framing on a declining business, and strip everything directional
when evidence is insufficient.
"""
from entity_intelligence.legacy_reconcile import (
    FLAT, UP, DOWN, NONE, _contradicts, _neutralize, _prune_kpi_list, reconcile_legacy,
)

HEADLINE = "The Business Is Standing Still"


def _stasis_memo():
    return {
        "type": "memo",
        "decisionLayer": {
            "briefing": {"summary": "Revenue shows adverse movement that needs attention. "
                                    "Revenue decline was driven by volume 100%."},
            "drivers": [{"title": "Revenue decline driven by volume", "contributionPct": 100.0}],
            "risks": [{"title": "Revenue change depends almost entirely on volume"}],
            "recommendations": [{"title": "Diversify Revenue beyond volume",
                                 "action": "Build secondary drivers"}],
            "forecastOutlook": {"metric": "Revenue",
                                "statement": "Revenue is projected to decline 11% over the next 12 months."},
        },
        "highlights": [{"title": "Revenue moved 22.5% year-over-year — a notable shift."}],
        "outlook": "Revenue is projected to decline 10.7% over the next 12 months — a material headwind.",
        "sections": [
            {"title": "Executive Summary",
             "paragraphs": ["Revenue has remained effectively flat for 5 periods."]},
            {"title": "Forecast Outlook",
             "paragraphs": ["Revenue is projected to decline 11%. Read with caution."]},
        ],
    }


# ── direction-driven classification ────────────────────────────────────────────────────

def test_flat_drops_both_growth_and_decline():
    assert _contradicts("Revenue is projected to decline 11%.", FLAT)
    assert _contradicts("Volume drove this 30.8% gain.", FLAT)
    assert _contradicts("Sustain this 30.8% growth rate.", FLAT)
    assert _contradicts("Overall, the business is in a risk posture.", FLAT)


def test_up_keeps_growth_drops_decline():
    assert not _contradicts("Revenue grew 30 percent, sustaining the growth rate.", UP)
    assert _contradicts("Revenue is projected to decline 11%.", UP)
    assert _contradicts("Revenue is in a risk posture.", UP)


def test_down_keeps_decline_drops_growth():
    assert not _contradicts("Revenue is projected to decline 11%.", DOWN)
    assert _contradicts("Volume drove this 30.8% gain.", DOWN)        # tautology + wrong dir
    assert _contradicts("Sustain this 30.8% growth rate.", DOWN)


def test_none_drops_all_directional():
    for d in ("Revenue grew 12%.", "Revenue declined 12%.", "Revenue is in a risk posture."):
        assert _contradicts(d, NONE), d


def test_tautology_and_incoherence_always_dropped():
    for direction in (FLAT, UP, DOWN, NONE):
        assert _contradicts("Volume accounts for 100% of the Revenue change.", direction)
        assert _contradicts("double down on what is working.", direction)
        assert _contradicts("Margin % declined 158.6% year-over-year.", direction)   # >100%


def test_governed_flat_sentences_are_kept_every_direction():
    for direction in (FLAT, UP, DOWN, NONE):
        for s in ("The business is not declining — it is standing still.",
                  "The challenge is creating growth, not stopping a decline.",
                  "The forecast extends a plateau, not a decline."):
            assert not _contradicts(s, direction), (direction, s)


# ── memo reconciliation (flat) ───────────────────────────────────────────────────────────

def test_memo_legacy_blocks_reconciled_when_flat():
    memo = _stasis_memo()
    reconcile_legacy(memo, kind="memo", direction=FLAT, headline=HEADLINE)
    blob = str(memo).lower()
    assert "decline 11%" not in blob and "decline 10.7%" not in blob
    assert "risk posture" not in blob and "adverse movement" not in blob
    assert "driven by volume" not in blob and "moved 22.5%" not in blob
    assert memo["decisionLayer"]["forecastOutlook"]["statement"]
    assert "%" not in memo["decisionLayer"]["forecastOutlook"]["statement"]
    assert memo["decisionLayer"]["drivers"] == []
    assert any("effectively flat" in p for s in memo["sections"]
               for p in s.get("paragraphs", []))


def test_down_business_keeps_its_decline_prose():
    memo = _stasis_memo()
    reconcile_legacy(memo, kind="memo", direction=DOWN, headline="Current Trajectory Suggests Erosion")
    # decline survives on a declining business …
    assert "decline 11%" in str(memo)
    # … but the volume tautology is still scrubbed
    assert "driven by volume" not in str(memo).lower()


# ── SCQA insight items drop whole ────────────────────────────────────────────────────────

def test_executive_insights_items_dropped_whole_when_flat():
    dash = {"type": "dashboard", "executiveInsights": [
        {"observation": "Revenue rose strongly", "driver": "Volume drove this 22.5% gain.",
         "recommendation": "Sustain this 22.5% growth rate."},
        {"observation": "Customer count steady", "driver": "No material change.",
         "recommendation": "Maintain service levels."}]}
    reconcile_legacy(dash, kind="dashboard", direction=FLAT, headline=HEADLINE)
    assert [i["observation"] for i in dash["executiveInsights"]] == ["Customer count steady"]


# ── presentation structural fixes ────────────────────────────────────────────────────────

def test_presentation_stat_hero_kpi_reconciled_when_flat():
    pres = {
        "type": "presentation", "subtitle": "Risk Briefing", "slideCount": 4,
        "slides": [
            {"id": "slide_hero", "type": "hero", "title": "Report", "subtitle": "Risk Briefing",
             "description": "This review centres on revenue down 50.6%."},
            {"id": "slide_stat", "type": "stat", "label": "Revenue", "value": "$3.9K",
             "change": "-50.9", "context": "Revenue moved -50.9% across the analysed period."},
            {"id": "slide_kpi", "type": "kpi", "title": "Executive KPI Summary",
             "kpis": [{"label": "Revenue", "value": "$2.3K", "change": "-3.7"},
                      {"label": "Total", "value": "22.0K", "change": "-50.6"},
                      {"label": "Record Count", "value": "2.2K", "change": None}]},
            {"id": "summary", "type": "summary", "title": "Key Takeaways"},
        ],
    }
    reconcile_legacy(pres, kind="presentation", direction=FLAT, headline=HEADLINE)
    ids = [s["id"] for s in pres["slides"]]
    assert "slide_stat" not in ids
    assert pres["slideCount"] == len(pres["slides"])
    assert pres["slides"][0]["subtitle"] == HEADLINE and "50.6%" not in str(pres["slides"][0])
    kpi = next(s for s in pres["slides"] if s["type"] == "kpi")
    assert [k["label"] for k in kpi["kpis"]] == ["Revenue"]


def test_kpi_prune_never_empties_the_row():
    items = [{"label": "Total", "value": "1"}, {"label": "Record Count", "value": "2"}]
    _prune_kpi_list(items)
    assert len(items) == 1


def test_reconcile_is_safe_on_garbage():
    assert reconcile_legacy({}, kind="memo", direction=FLAT) == []
    assert reconcile_legacy(None, kind="memo", direction=FLAT) == []
