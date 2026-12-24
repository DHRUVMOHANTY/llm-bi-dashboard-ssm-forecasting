"""
Phase 26 S3 — Narrative Arc Enforcer.

Consumes list[ExecutiveInsight] (from S2) + an archetype id (from narrative_planner)
and produces a 3-act NarrativeArc that structures every artifact the way a consulting
deck would:

  Act 1 — Situation:    What is happening right now (the facts)
  Act 2 — Complication: The tension, risk, or opportunity (why leadership must act)
  Act 3 — Resolution:   The recommended path forward (forecast + actions)

Which act carries the most weight shifts by archetype:
  growth_story → Act 1 leads with wins; Act 2 surfaces threats to momentum
  risk_alert   → Act 2 is heavy with the critical failures; Act 1 is brief context
  turnaround   → Act 1 = what works; Act 2 = what fails; Act 3 = recovery
  opportunity  → Act 2 is the signal; Act 3 shows how to capture it
  steady_state → Act 2 is the forecast horizon (the "what next?")

All routing is deterministic. The LLM is not involved.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

_SEVERITY_ORDER: dict[str, int] = {"critical": 0, "high": 1, "medium": 2, "low": 3}


# ── Output models ────────────────────────────────────────────────────────────

class NarrativeAct(BaseModel):
    """One act in the 3-act narrative arc."""
    act_id: str                                             # situation | complication | resolution
    label: str                                              # "The Situation", "The Risk", …
    headline: str                                           # one-sentence frame for a presenter
    insights: list = Field(default_factory=list)            # list[ExecutiveInsight]
    narrative_hook: str = ""                                # transition phrase to the next act


class NarrativeArc(BaseModel):
    """Full 3-act story arc — always 3 acts, always Situation → Complication → Resolution."""
    archetype_id: str
    title: str
    total_insights: int
    acts: list[NarrativeAct] = Field(default_factory=list)

    @property
    def situation(self) -> NarrativeAct:
        return self.acts[0]

    @property
    def complication(self) -> NarrativeAct:
        return self.acts[1]

    @property
    def resolution(self) -> NarrativeAct:
        return self.acts[2]


# ── Archetype configuration ──────────────────────────────────────────────────

_ARCHETYPE_TITLES: dict[str, str] = {
    "growth_story": "Growth Story",
    "risk_alert":   "Risk Briefing",
    "turnaround":   "Turnaround Analysis",
    "opportunity":  "Opportunity Scan",
    "steady_state": "Performance Review",
}

_ACT_CONFIGS: dict[str, dict[str, dict[str, str]]] = {
    "growth_story": {
        "situation": {
            "label":    "The Situation",
            "headline": "Performance is up — here is what is driving it.",
            "hook":     "But every growth story has a complication.",
        },
        "complication": {
            "label":    "The Complication",
            "headline": "What could erode this momentum — and what to watch.",
            "hook":     "The data points to a clear path forward.",
        },
        "resolution": {
            "label":    "The Resolution",
            "headline": "Where this trajectory leads and what to do to sustain it.",
            "hook":     "",
        },
    },
    "risk_alert": {
        "situation": {
            "label":    "The Context",
            "headline": "The baseline — where things stood before the risk emerged.",
            "hook":     "Here is what changed.",
        },
        "complication": {
            "label":    "The Risk",
            "headline": "This is the pattern that requires immediate leadership attention.",
            "hook":     "The window for response is narrowing.",
        },
        "resolution": {
            "label":    "The Path Forward",
            "headline": "Forecast and recommended actions to contain the risk.",
            "hook":     "",
        },
    },
    "turnaround": {
        "situation": {
            "label":    "What Is Working",
            "headline": "Not everything is in decline — this is the base to build on.",
            "hook":     "But the full picture is more complicated.",
        },
        "complication": {
            "label":    "What Is Failing",
            "headline": "These metrics are dragging performance and need priority attention.",
            "hook":     "A clear recovery path exists.",
        },
        "resolution": {
            "label":    "The Recovery Path",
            "headline": "Forecast and the actions that convert this situation into a turnaround.",
            "hook":     "",
        },
    },
    "opportunity": {
        "situation": {
            "label":    "The Baseline",
            "headline": "Current performance — stable enough to act from.",
            "hook":     "The data reveals an opening.",
        },
        "complication": {
            "label":    "The Opportunity",
            "headline": "A structural signal in the data points to untapped upside.",
            "hook":     "Here is how to capture it.",
        },
        "resolution": {
            "label":    "The Capture Plan",
            "headline": "Forecast trajectory and specific actions to convert insight into outcome.",
            "hook":     "",
        },
    },
    "steady_state": {
        "situation": {
            "label":    "The Current State",
            "headline": "Performance is stable — the baseline is holding.",
            "hook":     "The question is: what comes next?",
        },
        "complication": {
            "label":    "The Horizon",
            "headline": "Forecast and emerging signals that will shape the next period.",
            "hook":     "Stability creates the window to act.",
        },
        "resolution": {
            "label":    "The Opportunity",
            "headline": "With the baseline secure, here is where to invest for growth.",
            "hook":     "",
        },
    },
}


# ── Partitioning logic ────────────────────────────────────────────────────────

def _partition_insights(
    insights: list,
    archetype_id: str,
) -> tuple[list, list, list]:
    """Assign each ExecutiveInsight to situation / complication / resolution.

    Each insight appears in exactly one act (first-assignment wins).
    Any insight not claimed by the archetype routing falls through to resolution.
    """
    forecasts = [i for i in insights if i.source_kind == "forecast"]
    contextual = [i for i in insights if i.source_kind in ("correlation", "seasonality")]

    positives = [
        i for i in insights
        if i.polarity == "positive"
        and i.source_kind not in ("forecast", "correlation", "seasonality")
    ]
    negatives = sorted(
        [
            i for i in insights
            if i.polarity == "negative"
            and i.source_kind not in ("forecast", "correlation", "seasonality")
        ],
        key=lambda i: _SEVERITY_ORDER.get(i.severity, 2),  # critical first
    )
    neutrals = [
        i for i in insights
        if i.polarity in ("neutral", "mixed")
        and i.source_kind not in ("forecast", "correlation", "seasonality")
    ]
    opps = [i for i in insights if i.category == "opportunity"]

    if archetype_id == "growth_story":
        # Situation = top positive wins; complication = risks + contextual; resolution = forecast
        situation   = positives[:2]
        complication = negatives[:2] + contextual
        resolution  = forecasts + positives[2:]       # overflow positives are supporting detail

    elif archetype_id == "risk_alert":
        # Situation = thin positive/neutral context; complication = all the negatives; resolution = forward view
        situation   = positives[:1] + neutrals[:1]
        complication = negatives[:3]
        resolution  = forecasts + contextual

    elif archetype_id == "turnaround":
        # Split evenly: what works vs what fails; resolution = path forward
        situation   = positives[:2]
        complication = negatives[:2]
        resolution  = forecasts + contextual

    elif archetype_id == "opportunity":
        # Situation = stable baseline; complication = the opportunity signal; resolution = capture it.
        # Exclude opportunity-category insights from the neutral slot so they are not claimed
        # by situation before complication can use them.
        non_opp_neutrals = [n for n in neutrals if n.category != "opportunity"]
        situation   = positives[:1] + non_opp_neutrals[:1]
        complication = contextual if contextual else opps[:2]
        resolution  = forecasts + positives[1:]

    else:  # steady_state (default)
        # Complication = forecast (the "what next?"); resolution = where to invest
        situation   = positives[:1] + neutrals[:1]
        complication = forecasts
        resolution  = contextual + positives[1:]

    # Deduplicate by metric — first act wins
    assigned: set[str] = set()

    def _dedup(lst: list) -> list:
        result = []
        for item in lst:
            key = item.metric
            if key not in assigned:
                assigned.add(key)
                result.append(item)
        return result

    s = _dedup(situation)
    c = _dedup(complication)
    r = _dedup(resolution)

    # Catch-all: any insight not yet routed falls to resolution
    for item in insights:
        if item.metric not in assigned:
            assigned.add(item.metric)
            r.append(item)

    return s, c, r


# ── Public API ────────────────────────────────────────────────────────────────

def build_arc(
    insights: list,
    archetype_id: str,
    *,
    archetype_title: str | None = None,
) -> NarrativeArc:
    """Build a 3-act NarrativeArc from a list of ExecutiveInsights.

    Args:
        insights:        list[ExecutiveInsight] from generate_insights().
        archetype_id:    growth_story | risk_alert | turnaround | opportunity | steady_state.
        archetype_title: optional override for the arc/deck title.

    Returns:
        NarrativeArc with exactly 3 NarrativeAct objects (some may have empty insight lists).
    """
    cfg = _ACT_CONFIGS.get(archetype_id, _ACT_CONFIGS["steady_state"])
    title = archetype_title or _ARCHETYPE_TITLES.get(archetype_id, "Performance Analysis")

    s_ins, c_ins, r_ins = _partition_insights(insights, archetype_id) if insights else ([], [], [])

    return NarrativeArc(
        archetype_id=archetype_id,
        title=title,
        total_insights=len(insights),
        acts=[
            NarrativeAct(
                act_id="situation",
                label=cfg["situation"]["label"],
                headline=cfg["situation"]["headline"],
                insights=s_ins,
                narrative_hook=cfg["situation"]["hook"],
            ),
            NarrativeAct(
                act_id="complication",
                label=cfg["complication"]["label"],
                headline=cfg["complication"]["headline"],
                insights=c_ins,
                narrative_hook=cfg["complication"]["hook"],
            ),
            NarrativeAct(
                act_id="resolution",
                label=cfg["resolution"]["label"],
                headline=cfg["resolution"]["headline"],
                insights=r_ins,
                narrative_hook=cfg["resolution"]["hook"],
            ),
        ],
    )
