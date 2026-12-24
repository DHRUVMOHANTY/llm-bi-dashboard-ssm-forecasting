"""
Phase 44 — compose NarrativeGraph from the governed decision block.

Proves the integration end to end on a Chinook-shaped block: the canonical graph is built only
from fields the governed block already carries (no invention, the 'Recommended:' line becomes the
decision not a fact).
"""
from __future__ import annotations

from narrative_graph import compose_from_decision_layer


def _block() -> dict:
    return {
        "briefing": {
            "summary": "Revenue is broadly stable.",
            "keyTakeaways": [
                "Revenue is broadly stable",
                "Revenue decline was driven primarily by volume (Total), which accounts for 100% of the change YoY.",
                "Revenue movement relies on volume; a reversal in volume would directly erode Revenue "
                "over the next 12 months with no second lever to absorb it.",
                "Recommended: Build secondary Revenue drivers so the outlook does not rest on volume.",
                "Revenue is projected to decline 11% over the next 12 months.",
            ],
            "confidence": 0.92,
        },
        "drivers": [{
            "title": "Revenue decline driven by volume", "type": "volume", "contributionPct": 100.0,
            "direction": "negative", "confidence": 0.9, "metric": "Revenue", "dimensionValue": "Total",
            "evidence": "Revenue decline was driven primarily by volume (Total), which accounts for 100% of the change YoY.",
        }],
        "risks": [{
            "title": "Revenue change depends almost entirely on volume", "type": "concentration",
            "severity": 0.9, "severityLabel": "high", "confidence": 0.9, "metric": "Revenue",
            "impact": "Revenue movement relies on volume; a reversal in volume would erode Revenue.",
            "timeframe": "over the next 12 months", "evidence": ["Volume = 100% of YoY change"],
        }],
        "recommendations": [{
            "title": "Build secondary Revenue drivers",
            "action": "Build secondary Revenue drivers so the outlook does not rest on volume.",
            "rationale": "Reduce single-lever dependence.", "urgency": "moderate", "confidence": 0.8,
        }],
        "forecastOutlook": {
            "metric": "Revenue", "statement": "Revenue is projected to decline 11% over the next 12 months.",
            "growthPct": -11.0, "horizon": 12, "confidence": 0.6, "confidenceLabel": "moderate",
            "scenarioRange": None,
        },
        "fallback": None,
    }


def _leadership() -> dict:
    return {
        "recommendedAction": "Build secondary Revenue drivers so the outlook does not rest on volume.",
        "why": "The outlook rests on a single lever.",
        "costOfInaction": "If volume reverses, Revenue erodes with nothing to absorb it.",
        "confidence": 77.0,  # 0..100 on the card
        "opportunities": [
            {"title": "Diversify revenue mix", "rationale": "Reduce single-lever dependence.", "confidence": 60},
        ],
    }


def test_compose_maps_only_real_fields():
    g = compose_from_decision_layer(_block(), subject="Chinook", leadership=_leadership(),
                                    headline="The business is standing still", archetype="strategic_stagnation")
    # The 'Recommended:' takeaway is the decision, NOT a fact.
    assert all(not f.statement.lower().startswith("recommended") for f in g.facts)
    assert len(g.facts) == 4
    assert len(g.drivers) == 1 and g.drivers[0].contribution_pct == 100.0
    assert len(g.risks) == 1 and g.risks[0].severity == "high"
    assert len(g.forecasts) == 1 and g.forecasts[0].projected_change_pct == -11.0
    assert len(g.opportunities) == 1
    assert g.decision and g.decision.headline.startswith("Build secondary Revenue drivers")
    assert g.decision.confidence == 0.77            # 77/100 normalised
    assert g.decision.cost_of_inaction
    # interpretive 'so what' lines become implications
    assert any("relies on volume" in im.statement for im in g.implications)
    # node ids are unique (no collisions across collections)
    ids = [n.id for coll in (g.facts, g.drivers, g.risks, g.opportunities, g.forecasts,
                             g.implications, g.evidence) for n in coll]
    assert len(ids) == len(set(ids))


def test_empty_block_yields_empty_graph_not_filler():
    g = compose_from_decision_layer({}, subject="Empty")
    assert g.facts == () and g.drivers == () and g.risks == ()
    assert g.decision is None
