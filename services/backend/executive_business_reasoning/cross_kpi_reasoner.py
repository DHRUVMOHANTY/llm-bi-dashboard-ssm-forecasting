"""
Phase 69, Module 3 — Cross-KPI Reasoning Engine.

Reasons over a KPI TOGETHER WITH its causally-related neighbors (Module 4's graph), never in
isolation — the mission's own example ("Payroll up, Hiring up, Attrition up = expansion with a
retention problem") is one instance of a small, domain-general archetype set keyed on
``concept_role``/``polarity`` (the same closed, shared vocabulary every pack already authors), not
a hardcoded metric pairing. A pattern only fires when the causal graph actually links the two
concepts (``causal_graph.related_concepts``) — this is deliberately NOT a free cross-product over
every pair of KPIs in a domain, which would fabricate relationships the pack never authored.
"""
from __future__ import annotations

from ._common import better_direction, observed_move, pack_for, resolve_concept
from .causal_graph import related_concepts
from .models import CausalGraph, CrossKPIPattern


def _good(direction: str, better: str | None) -> bool | None:
    if better is None or direction == "flat":
        return None
    return direction == better


def _pair_pattern(target_name: str, target_good: bool | None,
                   neighbor_name: str, neighbor_role: str,
                   neighbor_dir: str, neighbor_good: bool | None) -> tuple[str, str] | None:
    if target_good is True and neighbor_role == "cost" and neighbor_dir == "up":
        return ("growth_at_cost",
                f"{target_name} improved, but {neighbor_name} is rising alongside it — growth "
                f"funded by increasing cost, not yet proven efficient.")
    if target_good is True and neighbor_good is False and neighbor_role == "retention":
        return ("growth_with_retention_risk",
                f"{target_name} is improving while {neighbor_name} is deteriorating — expansion "
                f"alongside a retention problem.")
    if target_good is True and neighbor_good is True:
        return ("efficiency_gain",
                f"{target_name} improved together with {neighbor_name} — a reinforcing gain, not "
                f"an isolated move.")
    if target_good is False and neighbor_good is False:
        return ("compounding_decline",
                f"{target_name} and the causally-linked {neighbor_name} are both deteriorating "
                f"together — a compounding weakness, not an isolated one.")
    if target_good is False and neighbor_good is True:
        return ("isolated_weakness",
                f"{target_name} is declining even though the causally-linked {neighbor_name} is "
                f"healthy — the weakness looks isolated to {target_name}, not systemic.")
    return None


def reason_cross_kpi(metric: str, bundle, adapter, graph: CausalGraph) -> list[CrossKPIPattern]:
    """Cross-KPI patterns for ``metric`` and each of its causally-related neighbors. Empty (never
    fabricated) when the metric is unauthored or has no causal-graph coverage."""
    pack = pack_for(adapter)
    target_concept = resolve_concept(metric, adapter)
    if pack is None or target_concept is None:
        return []
    target_dir, _ = observed_move(target_concept.name, bundle, adapter)
    target_good = _good(target_dir, better_direction(target_concept))
    if target_dir == "flat":
        return []

    patterns: list[CrossKPIPattern] = []
    for neighbor_id in related_concepts(target_concept.id, graph):
        neighbor = pack.concepts.get(neighbor_id)
        if neighbor is None:
            continue
        neighbor_dir, _ = observed_move(neighbor.name, bundle, adapter)
        if neighbor_dir == "flat":
            continue
        neighbor_good = _good(neighbor_dir, better_direction(neighbor))
        matched = _pair_pattern(target_concept.name, target_good, neighbor.name,
                                 neighbor.concept_role, neighbor_dir, neighbor_good)
        if matched is None:
            continue
        label, narrative = matched
        confidence = 0.8 if (target_good is not None and neighbor_good is not None) else 0.6
        patterns.append(CrossKPIPattern(label=label, narrative=narrative,
                                         kpis=(target_concept.id, neighbor_id),
                                         confidence=confidence))
    return patterns
