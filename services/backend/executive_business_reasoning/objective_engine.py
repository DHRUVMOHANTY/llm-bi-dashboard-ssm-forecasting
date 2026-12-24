"""
Phase 69, Module 1 — Executive Objective Engine.

Each Knowledge Pack may author an explicit ``executive_objectives`` block in ``narratives.json``
(name, id, primary_kpis). When a pack hasn't (most of the 14 domains, today), objectives are
DERIVED deterministically from the SAME authored ``concept_role``/``polarity``/``importance``
metadata every other engine already reads — grouping a domain's measure concepts by role into a
small, domain-general objective vocabulary (Grow Revenue, Reduce Cost, Retain Customers, …).

This mirrors the discipline the v2.0 audit established: a role-keyed lookup table is a
generalization over a small, closed, shared vocabulary (``ConceptRole``), not a per-metric
special case — every domain benefits automatically, authored or not.
"""
from __future__ import annotations

from ._common import pack_for
from .models import ExecutiveObjective

# concept_role -> objective label. Deliberately role-general (not metric-named): the same map
# produces "Reduce Cost" whether the cost concept is HR's payroll_cost or Manufacturing's
# maintenance_cost. Only measure-bearing roles that plausibly anchor an executive objective are
# listed; dimension-only roles (category, location, identifier, …) never produce an objective.
_ROLE_OBJECTIVE: dict[str, str] = {
    "revenue": "Grow Revenue",
    "cost": "Reduce Cost",
    "profit": "Improve Profitability",
    "margin": "Protect Margin",
    "price": "Optimize Pricing",
    "quantity": "Increase Volume",
    "discount": "Manage Discounting",
    "rating": "Improve Quality",
    "performance": "Improve Performance",
    "inventory": "Optimize Inventory",
    "retention": "Retain Customers",
    "outcome": "Improve Conversion",
    "utilization": "Improve Utilization",
    "throughput": "Increase Throughput",
}

_MAX_PRIMARY_KPIS_PER_OBJECTIVE = 3


def _derive_objectives(pack) -> list[ExecutiveObjective]:
    groups: dict[str, list[str]] = {}
    for cid, concept in pack.concepts.items():
        if concept.entity_type != "measure":
            continue
        label = _ROLE_OBJECTIVE.get(concept.concept_role)
        if not label:
            continue
        groups.setdefault(label, []).append(cid)

    objectives: list[ExecutiveObjective] = []
    for i, label in enumerate(sorted(groups)):
        cids = groups[label]
        ranked = sorted(cids, key=lambda c: (-pack.concepts[c].importance, c))
        objectives.append(ExecutiveObjective(
            id=f"derived_{i}", name=label,
            primary_kpis=tuple(ranked[:_MAX_PRIMARY_KPIS_PER_OBJECTIVE]), source="derived"))
    return objectives


def _authored_objectives(pack) -> list[ExecutiveObjective]:
    authored = pack.narratives.get("executive_objectives") or []
    out = []
    for o in authored:
        out.append(ExecutiveObjective(
            id=str(o.get("id", "")), name=str(o.get("name", "")),
            primary_kpis=tuple(o.get("primary_kpis", []) or ()), source="authored"))
    return out


def executive_objectives(adapter) -> list[ExecutiveObjective]:
    """A domain's Executive Objectives — authored if the pack names them, derived otherwise.
    Empty (never fabricated) when the adapter/pack is unavailable."""
    pack = pack_for(adapter)
    if pack is None:
        return []
    authored = _authored_objectives(pack)
    if authored:
        return authored
    return _derive_objectives(pack)


def match_objective(concept_id: str | None,
                     objectives: list[ExecutiveObjective]) -> ExecutiveObjective | None:
    """The objective (if any) that names ``concept_id`` as one of its primary KPIs."""
    if not concept_id:
        return None
    return next((o for o in objectives if concept_id in o.primary_kpis), None)
