"""
Narrative Drafting (Phase 50, Part 5).

Deterministic draft narrative phrases keyed on a concept's business role and the direction of
movement — e.g. *Yield down → "Operational efficiency declined."* These are neutral, factual
drafts for the reviewer to accept or rewrite. No LLM, no recommendations, no hallucinated cause.
"""

from __future__ import annotations

from .models import AnalyzedSchema

# concept_role → the draft phrase describing a *notable / adverse* movement of the metric, framed
# in business terms. Keyed on role (not raw direction) so a loss-type and a volume-type metric that
# share the 'throughput' role both read correctly. Matches the brief's worked examples.
_ADVERSE_PHRASE: dict[str, str] = {
    "revenue": "Revenue declined.",
    "cost": "Costs increased.",
    "profit": "Profit declined.",
    "margin": "Margins compressed.",
    "quantity": "Volume decreased.",
    "throughput": "Distribution efficiency deteriorated.",
    "utilization": "Operational efficiency declined.",
    "inventory": "Inventory levels increased.",
    "retention": "Retention weakened.",
    "outcome": "The outcome rate worsened.",
    "rating": "Satisfaction declined.",
    "price": "Pricing shifted materially.",
}

# Factual up/down phrasing, for the reviewer who wants both directions.
_FACTUAL: dict[str, tuple[str, str]] = {
    "revenue": ("Revenue increased.", "Revenue declined."),
    "cost": ("Costs increased.", "Costs decreased."),
    "quantity": ("Volume increased.", "Volume decreased."),
    "throughput": ("Throughput increased.", "Throughput decreased."),
    "utilization": ("Operational efficiency improved.", "Operational efficiency declined."),
    "inventory": ("Inventory levels increased.", "Inventory levels decreased."),
    "margin": ("Margins widened.", "Margins compressed."),
}


def concept_phrase(concept_role: str, polarity: str = "neutral") -> str:
    """A neutral draft phrase describing a notable movement of a concept with this business role —
    e.g. utilization → 'Operational efficiency declined.', throughput → 'Distribution efficiency
    deteriorated.'. A draft only; the reviewer accepts or rewrites it. Empty when unknown."""
    return _ADVERSE_PHRASE.get(concept_role, "")


def both_directions(concept_role: str) -> dict[str, str]:
    up_down = _FACTUAL.get(concept_role)
    return {"up": up_down[0], "down": up_down[1]} if up_down else {}


def draft_narratives(domain: str, analyzed: AnalyzedSchema) -> dict:
    """Draft the pack's narrative vocabulary from the analyzed schema — deterministic, generic."""
    dims = sorted({c.name.replace("_", " ").lower() for c in analyzed.dimensions()})
    actors = dims[:4] or ["records"]
    subject_plural = " and ".join(actors[:2]) if len(actors) >= 2 else actors[0]
    return {
        "domain": domain,
        "subject_singular": f"the {domain} business",
        "subject_plural": subject_plural,
        "metric_noun": "performance",
        "actor_terms": actors,
    }
