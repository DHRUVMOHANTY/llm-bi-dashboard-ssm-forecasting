"""
Deterministic suggestion engine.

Reads the dataset's already-computed signals (time series, dimensions, narrative_signals)
against the current intent and proposes a few high-value next steps the user hasn't taken.
Pure rules, ranked, deduped against what the intent already expresses.
"""
from __future__ import annotations

from typing import Any

from intent_engine.models import CommunicationIntent
from .models import Suggestion


def _title(col: str) -> str:
    return col.replace("_", " ").title()


def suggest(intent: CommunicationIntent, metadata: Any, max_n: int = 4) -> list[Suggestion]:
    """Proactive next steps grounded in the data + intent. Returns at most `max_n`."""
    out: list[Suggestion] = []
    focus_blob = " ".join(intent.focus).lower()

    ts = getattr(metadata, "time_series", None)
    dims = list(getattr(metadata, "dimensions", []) or [])
    signals = list(getattr(metadata, "narrative_signals", []) or [])

    # 1. Forecasting — the dataset supports it but the intent doesn't ask for it.
    if ts and getattr(ts, "is_forecast_ready", False) and "forecast" not in focus_blob and intent.density != "detailed":
        out.append(Suggestion(
            id="add_forecast",
            label="Add forecasting",
            reason="This dataset is forecast-ready — project the trend forward with the Mamba model.",
            patch={"density": "detailed"},
            prompt_suffix=" with forecasting",
        ))

    # 2. Risk / anomaly framing — strong negative or anomalous signals are present.
    risky = [s for s in signals if s.signal_type.value in ("decline_risk", "anomaly", "outlier_low", "bottom_performer")]
    if risky and intent.archetype != "risk_alert" and intent.surface == "presentation":
        top = risky[0]
        out.append(Suggestion(
            id="focus_risks",
            label="Focus on risks",
            reason=f"A {top.signal_type.value.replace('_', ' ')} signal on {_title(top.column)} is worth surfacing.",
            patch={"archetype": "risk_alert"},
        ))

    # 3. Compare a segment — a good comparison dimension exists and isn't in focus yet.
    cmp_dim = next(
        (d for d in dims
         if 2 <= getattr(d, "cardinality", 0) <= 12
         and d.column.lower() not in focus_blob),
        None,
    )
    if cmp_dim is not None:
        out.append(Suggestion(
            id="compare_dim",
            label=f"Compare by {_title(cmp_dim.column)}",
            reason=f"{_title(cmp_dim.column)} has {cmp_dim.cardinality} segments to break performance down by.",
            prompt_suffix=f" comparing {cmp_dim.column.replace('_', ' ')}",
        ))

    # 4. Sharpen the audience — none was specified.
    if intent.audience == "general":
        out.append(Suggestion(
            id="make_executive",
            label="Make it executive",
            reason="No audience was specified — frame it for leadership with a tighter narrative.",
            patch={"audience": "executive"},
        ))

    # 5. Strong growth present but the story isn't a growth story.
    growth = [s for s in signals if s.signal_type.value in ("growth_leader", "top_performer", "outlier_high")]
    if growth and intent.archetype not in ("growth_story", "risk_alert") and intent.surface == "presentation":
        out.append(Suggestion(
            id="focus_growth",
            label="Lead with growth",
            reason=f"{_title(growth[0].column)} shows standout momentum — make it the headline.",
            patch={"archetype": "growth_story"},
        ))

    return out[:max_n]
