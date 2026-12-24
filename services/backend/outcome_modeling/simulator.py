"""
Phase 38.4 / 38.5 — qualitative outcome simulation.

Translates the canonical decision (archetype + direction + confidence) into best / base / worst
narratives, each with an upside, a downside and the risk drivers that could move it. The
language is deterministic and archetype-keyed — it describes DIRECTION, never a fabricated
magnitude. When evidence is insufficient or confidence is low it returns honest uncertainty
rather than an invented upside (38.11).

This runs no forecasting and no causal analysis; it puts words to a direction the decision layer
already established.
"""
from __future__ import annotations

from .models import BASE, BEST, WORST, ScenarioCase

_UNCERTAIN = "Outcome uncertain — insufficient evidence to estimate impact."


def simulate_cases(*, archetype: str, metric: str, entity: str | None,
                   confidence_label: str, sufficient: bool,
                   likelihoods: dict[str, str], opportunity_weak: bool = False) -> list[ScenarioCase]:
    if not sufficient:
        return [ScenarioCase(label=l, narrative=_UNCERTAIN, upside="", downside="",
                             risk_drivers=["Insufficient evidence to model an outcome."],
                             likelihood="uncertain") for l in (BEST, BASE, WORST)]

    spec = _SPECS.get(archetype, _SPECS["_default"])
    ent = entity or "the emerging segment"
    risk_lead = spec["risk"](metric, ent)
    if confidence_label == "Low":
        risk_lead = ["Confidence is low — treat these scenarios as directional only."] + risk_lead
    if opportunity_weak:
        risk_lead = risk_lead + ["The opportunity signal is weak and may not materialise."]

    cases: list[ScenarioCase] = []
    for label in (BEST, BASE, WORST):
        narrative = spec[label](metric, ent)
        if confidence_label == "Low" and label == BEST:
            # don't oversell the upside on weak evidence
            narrative += " (uncertain on current evidence)"
        cases.append(ScenarioCase(
            label=label, narrative=narrative,
            upside=spec["upside"](metric, ent), downside=spec["downside"](metric, ent),
            risk_drivers=risk_lead, likelihood=likelihoods.get(label, "plausible")))
    return cases


# ── archetype scenario specifications (qualitative) ──────────────────────────────────
# Each is a dict of callables so the metric / entity is substituted without f-string sprawl.

_SPECS: dict[str, dict] = {
    "strategic_stagnation": {
        BEST: lambda m, e: f"{m} growth momentum is restored as new channels take hold.",
        BASE: lambda m, e: f"{m} growth resumes slowly; the flat trajectory begins to lift.",
        WORST: lambda m, e: f"No measurable improvement — {m} remains flat.",
        "upside": lambda m, e: f"New growth channels (e.g. {e}) emerge and start to compound.",
        "downside": lambda m, e: "The investment produces no measurable lift.",
        "risk": lambda m, e: [f"The {m} growth signal is early and unproven.",
                              "Building a new engine takes time before any lift appears."],
    },
    "growth_concentration": {
        BEST: lambda m, e: f"{m} accelerates as the proven {e} segment scales.",
        BASE: lambda m, e: f"{m} growth continues at roughly its current pace.",
        WORST: lambda m, e: f"The concentrated driver plateaus and {m} growth stalls.",
        "upside": lambda m, e: f"The leading {e} segment compounds faster than trend.",
        "downside": lambda m, e: "Concentration deepens, increasing fragility with no offset.",
        "risk": lambda m, e: [f"Growth depends heavily on {e}.",
                              f"A shock to {e} would have no buffer."],
    },
    "growth_acceleration": {
        BEST: lambda m, e: f"{m} growth accelerates further as momentum compounds.",
        BASE: lambda m, e: f"{m} continues to grow at a healthy pace.",
        WORST: lambda m, e: f"Growth decelerates back toward trend.",
        "upside": lambda m, e: "Momentum sustains above the historical trend.",
        "downside": lambda m, e: "The acceleration proves temporary.",
        "risk": lambda m, e: ["Recent acceleration may not persist."],
    },
    "controlled_decline": {
        BEST: lambda m, e: f"Decisive action arrests the slide and {m} stabilises.",
        BASE: lambda m, e: f"The deterioration slows but {m} does not fully recover near-term.",
        WORST: lambda m, e: f"The decline continues despite action; pressure persists.",
        "upside": lambda m, e: "Early intervention preserves the base before erosion compounds.",
        "downside": lambda m, e: "Action is mis-targeted or too late and the decline continues.",
        "risk": lambda m, e: [f"The driver of the {m} decline may be structural.",
                              "The forward trajectory points to further softening."],
    },
    "structural_risk": {
        BEST: lambda m, e: f"Structural mitigation stabilises {m} and contains the risk.",
        BASE: lambda m, e: f"The risk is contained but {m} stays under pressure.",
        WORST: lambda m, e: f"The structural risk materialises and {m} deteriorates.",
        "upside": lambda m, e: "Reducing the structural exposure removes a major fragility.",
        "downside": lambda m, e: "Mitigation is costly and the exposure remains.",
        "risk": lambda m, e: ["The exposure is structural, not cyclical."],
    },
    "turnaround_required": {
        BEST: lambda m, e: f"The turnaround takes hold and {m} returns to growth.",
        BASE: lambda m, e: f"The decline is halted; {m} steadies before recovering.",
        WORST: lambda m, e: f"The turnaround fails to land and {m} keeps falling.",
        "upside": lambda m, e: "A decisive reset restores the trajectory.",
        "downside": lambda m, e: "Execution falls short and the decline resumes.",
        "risk": lambda m, e: ["Turnarounds are execution-dependent and time-sensitive."],
    },
    "mixed_picture": {
        BEST: lambda m, e: "Investigation surfaces a clear driver and sharpens the next move.",
        BASE: lambda m, e: "The picture stays mixed; targeted monitoring continues.",
        WORST: lambda m, e: "Ambiguity persists and the window to act narrows.",
        "upside": lambda m, e: "A dominant driver emerges from the noise.",
        "downside": lambda m, e: "Resources are spent investigating with no clear payoff.",
        "risk": lambda m, e: ["No single driver currently dominates.",
                              "The evidence is presently inconclusive."],
    },
    "_default": {
        BEST: lambda m, e: f"{m} improves relative to the do-nothing path.",
        BASE: lambda m, e: f"{m} holds broadly in line with expectations.",
        WORST: lambda m, e: f"{m} underperforms the intended effect.",
        "upside": lambda m, e: "The action delivers its intended effect.",
        "downside": lambda m, e: "The action under-delivers.",
        "risk": lambda m, e: ["Outcome depends on execution and external conditions."],
    },
}
