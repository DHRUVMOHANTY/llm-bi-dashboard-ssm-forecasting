"""
Semantic focus resolver (Phase 20.5, slice 5; spec req #6).

Resolves a free-text studio prompt against the *semantic model's own vocabulary* —
business entities (Customer, Order), measures (Revenue, Margin %, Profit), and
dimensions (Region, Segment) — instead of raw CSV columns. This is what lets a user
type "show margin and revenue by region, monthly" and have the studio bind to the
real model nodes (the way Looker's natural-language / Power BI Q&A resolve to a
semantic dataset, not table.column strings).

Deterministic: token + synonym overlap against the model's names. No LLM.
"""

from __future__ import annotations

import re

from communication_planner.planner import _FOCUS_SYNONYMS
from metric_engine.models import MetricCatalog
from semantic_model.models import SemanticModel

from .models import SemanticFocus

_TIME_GRAIN_WORDS = {
    "daily": "day", "day": "day", "weekly": "week", "week": "week",
    "monthly": "month", "month": "month", "quarterly": "quarter", "quarter": "quarter",
    "yearly": "year", "annual": "year", "annually": "year", "year": "year",
}


def resolve_semantic_focus(
    prompt: str, model: SemanticModel, catalog: MetricCatalog
) -> SemanticFocus:
    low = f" {prompt.lower()} "

    measure_names = [m.name for m in model.all_measures()]
    # Skip descriptive dimensions (names/addresses/notes): they aren't slice-bys and, once
    # entity-qualified (e.g. "Customer Desc"), a prompt word like "customer" would match a
    # whole pile of them. Real categorical/geographic slices remain matchable.
    dim_names = [d.name for d in model.all_dimensions() if d.kind != "descriptive"]
    entity_names = [e.name for e in model.entities]

    measures, m_matched = _match(low, measure_names)
    dimensions, d_matched = _match(low, dim_names)
    entities, e_matched = _match(low, entity_names)

    grain = next((g for w, g in _TIME_GRAIN_WORDS.items() if f" {w}" in low), None)

    matched = {**m_matched, **d_matched, **e_matched}
    return SemanticFocus(
        measures=measures, dimensions=dimensions, entities=entities,
        time_grain=grain, matched=matched,
    )


def _match(prompt_low: str, names: list[str]) -> tuple[list[str], dict[str, str]]:
    """Return (matched names, term→name map). Direct name-word hits outrank synonym hits,
    so "margin" leads with Margin % rather than the synonym-related Profit."""
    scored: list[tuple[int, int, str]] = []   # (-strength, model_order, name)
    matched: dict[str, str] = {}
    for order, name in enumerate(names):
        words = [w for w in re.findall(r"[a-z]+", name.lower()) if len(w) > 2]
        if not words:
            continue
        strength = 0
        hit_term: str | None = None
        # direct: a word of the node's own name appears in the prompt (strongest).
        for w in words:
            if w in prompt_low.split() or f" {w}" in prompt_low or f"{w} " in prompt_low:
                strength, hit_term = 2, w
                break
        # synonym: a related term appears in the prompt (weaker).
        if strength == 0:
            for w in words:
                for syn in _FOCUS_SYNONYMS.get(w, []):
                    if syn in prompt_low:
                        strength, hit_term = 1, syn
                        break
                if strength:
                    break
        if strength and hit_term:
            scored.append((-strength, order, name))
            matched.setdefault(hit_term, name)
    scored.sort()
    return [name for _, _, name in scored], matched
