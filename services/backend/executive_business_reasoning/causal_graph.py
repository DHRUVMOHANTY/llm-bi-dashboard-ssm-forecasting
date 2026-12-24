"""
Phase 69, Module 4 — Business Causal Graph.

Wraps the SAME authored ``kpi_dependency_graph`` that ``business_plausibility.causality``
activated in v2.0 (Ruleset 8) — real, per-domain, curated parent relationships (e.g. HR:
``"payroll_cost": ["headcount", "job_grade"]``). This module adds nothing new to the ontology; it
computes the reverse (children) edge set once, deterministically, and exposes a small typed
traversal API so Modules 3/5/6/8/9 share one causal substrate instead of five re-derivations.
"""
from __future__ import annotations

from ._common import dependency_graph
from .models import CausalGraph


def build_causal_graph(adapter) -> CausalGraph:
    """``parents[k]`` = the authored dependency list for concept ``k`` (what ``k`` depends on /
    is explained by). ``children[k]`` = every concept that names ``k`` as a parent (what ``k``
    itself explains) — the reverse edge, computed once here rather than by each consumer."""
    parents_raw = dependency_graph(adapter)
    parents = {k: tuple(v) for k, v in parents_raw.items()}
    children: dict[str, list[str]] = {}
    for child, parent_ids in parents_raw.items():
        for p in parent_ids:
            children.setdefault(p, []).append(child)
    return CausalGraph(parents=parents,
                        children={k: tuple(v) for k, v in children.items()})


def related_concepts(concept_id: str, graph: CausalGraph) -> tuple[str, ...]:
    """Every concept causally adjacent to ``concept_id`` — its parents AND its children — the
    set Module 3 reasons jointly over."""
    return tuple(dict.fromkeys((*graph.parents_of(concept_id), *graph.children_of(concept_id))))
