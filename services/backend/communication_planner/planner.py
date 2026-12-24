"""
Communication planner — CommunicationIntent × SemanticMetadata → CommunicationPlan.

Pure, deterministic mapping. It RESOLVES intent against the dataset (e.g. "profitability"
→ the Gross Margin column) and TRANSLATES audience/density/tone into the knobs the existing
pipeline already takes. It does not generate anything itself.
"""
from __future__ import annotations

import re
from typing import Any

from intent_engine.models import CommunicationIntent
from .models import CommunicationPlan

# Audience → theme id (must be a real backend theme; see presentation_builder._INDUSTRY_THEME).
_AUDIENCE_THEME: dict[str, str | None] = {
    "investor": "investor_pitch",
    "board": "boardroom_light",       # DS V3 — the board register is the light Boardroom system
    "finance": "boardroom_light",     # CFO lens — board-grade light register
    "executive": "boardroom_light",
    "operations": "boardroom_light",
    "general": None,  # let the industry default decide
}

# Audience → base storytelling intensity (0..1). Investors/boards want a crafted arc;
# operations wants dense facts.
_AUDIENCE_INTENSITY: dict[str, float] = {
    "investor": 0.85, "board": 0.72, "finance": 0.62, "executive": 0.75,
    "operations": 0.40, "general": 0.60,
}

# Focus-term synonyms → the words we expect to see inside a column name/title. Mirrors
# the dashboard insertion's _METRIC_SYNONYMS, widened with operational/geographic terms.
_FOCUS_SYNONYMS: dict[str, list[str]] = {
    "profitability": ["profit", "margin", "gross", "net", "earnings", "ebitda"],
    "profit": ["profit", "margin", "gross", "net", "earnings"],
    "margin": ["margin", "profit", "gross"],
    "efficiency": ["efficiency", "margin", "ratio", "utiliz", "productivity", "cost"],
    "revenue": ["revenue", "sales", "turnover", "income", "gross"],
    "sales": ["sales", "revenue", "orders", "units"],
    "cost": ["cost", "expense", "spend", "cogs"],
    "growth": ["growth", "change", "rate"],
    "retention": ["retention", "churn", "active", "repeat"],
    "churn": ["churn", "retention", "attrition", "lost"],
    "forecasting": ["forecast", "trend", "projected"],
    "forecast": ["forecast", "trend", "projected"],
    "inventory": ["inventory", "stock", "units", "quantity"],
    "supply chain": ["supply", "inventory", "lead", "fulfil", "logistics", "delivery"],
    "demand": ["demand", "orders", "units", "volume"],
    "pricing": ["price", "rate", "amount", "unit price"],
    "region": ["region", "country", "market", "geo", "territory"],
    "category": ["category", "segment", "product", "type", "class"],
    "channel": ["channel", "source", "medium"],
}


def _resolve_focus_columns(focus: list[str], metadata: Any) -> list[str]:
    """Match free-text focus terms to actual dataset columns (measures preferred, then
    dimensions), scoring by token + synonym overlap against the column name and title."""
    measures = list(getattr(metadata, "measures", []) or [])
    dimensions = list(getattr(metadata, "dimensions", []) or [])

    # Build the candidate haystacks once.
    candidates: list[tuple[str, str]] = []  # (column, haystack)
    for m in measures:
        candidates.append((m.column, f"{m.column} {getattr(m, 'suggested_title', '')}".lower()))
    for d in dimensions:
        tops = " ".join(getattr(d, "top_values", []) or [])
        candidates.append((d.column, f"{d.column} {tops}".lower()))

    resolved: list[str] = []
    for term in focus:
        tokens = set(re.findall(r"[a-z]+", term.lower()))
        expanded = set(tokens)
        for t in list(tokens):
            expanded.update(_FOCUS_SYNONYMS.get(t, []))
        # also expand the whole multi-word term (e.g. "supply chain")
        expanded.update(_FOCUS_SYNONYMS.get(term.lower(), []))

        best, best_score = None, 0
        for col, hay in candidates:
            score = sum(1 for w in expanded if len(w) > 2 and w in hay)
            if score > best_score:
                best, best_score = col, score
        if best and best not in resolved:
            resolved.append(best)
    return resolved


def _storytelling_intensity(intent: CommunicationIntent) -> float:
    base = _AUDIENCE_INTENSITY.get(intent.audience, 0.6)
    if intent.tone == "analytical":
        base = min(base, 0.55)        # analytical decks lead with rigour, not theatre
    if intent.tone == "operational":
        base = min(base, 0.45)
    if intent.risk_growth == "risk":
        base = min(1.0, base + 0.08)  # a risk story earns a little more emphasis
    if intent.density == "minimal":
        base = min(1.0, base + 0.05)  # fewer slides → each carries more weight
    return round(max(0.0, min(1.0, base)), 2)


def _synthesize_user_intent(intent: CommunicationIntent, focus_columns: list[str]) -> str:
    """A compact natural-language brief for the existing LLM prompt builder (prose only)."""
    parts: list[str] = []
    aud = {"investor": "investor-facing", "board": "board-level", "finance": "finance",
           "executive": "executive", "operations": "operational",
           "general": "business"}.get(intent.audience, "business")
    arc = (intent.archetype or "").replace("_", " ")
    lead = f"{aud} {arc}".strip() or aud
    parts.append(f"Produce a {lead} {intent.surface}.")
    if intent.focus:
        parts.append("Focus on " + ", ".join(intent.focus) + ".")
    if intent.time_framing:
        parts.append(f"Frame results on a {intent.time_framing} basis.")
    parts.append(f"Tone: {intent.tone}.")
    return " ".join(parts)


def plan_communication(intent: CommunicationIntent, metadata: Any) -> CommunicationPlan:
    """Translate a CommunicationIntent into the existing pipeline's knobs, resolved
    against the dataset. Deterministic and side-effect-free."""
    focus_columns = _resolve_focus_columns(intent.focus, metadata)
    theme = _AUDIENCE_THEME.get(intent.audience)

    rationale: list[str] = []
    rationale.append(f"Surface → {intent.surface}")
    rationale.append(f"Density '{intent.density}' → verbosity {intent.density}")
    if intent.archetype:
        rationale.append(f"Archetype forced to {intent.archetype.replace('_', ' ')}")
    else:
        rationale.append("Archetype left to the data (narrative planner decides)")
    if theme:
        rationale.append(f"Audience {intent.audience} → {theme} theme")
    if focus_columns:
        rationale.append("Focus resolved to: " + ", ".join(focus_columns))
    elif intent.focus:
        rationale.append("Focus noted (no matching column): " + ", ".join(intent.focus))

    return CommunicationPlan(
        surface=intent.surface,
        verbosity=intent.density,            # density and verbosity share the minimal/medium/detailed vocabulary
        archetype_override=intent.archetype,
        theme=theme,
        audience=intent.audience,
        tone=intent.tone,
        focus_terms=intent.focus,
        focus_columns=focus_columns,
        storytelling_intensity=_storytelling_intensity(intent),
        user_intent=_synthesize_user_intent(intent, focus_columns),
        rationale=rationale,
    )
