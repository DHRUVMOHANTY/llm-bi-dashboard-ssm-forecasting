"""
Hierarchy detection for the semantic model — the drill paths a user expects to
expand in any BI tool: a Date hierarchy (Year ▸ Quarter ▸ Month ▸ Day), a
Geography hierarchy (Country ▸ State ▸ City), and category trees surfaced by the
relationship engine's self-reference / snowflake detection.

Deterministic and additive: hierarchies only appear when their levels actually
exist among the model's dimensions.
"""

from __future__ import annotations

from relationship_engine.models import RelationshipGraph

from .models import Dimension, Entity, Hierarchy, TimeDimension

# Geographic levels in coarse → fine order; matched against dimension names.
_GEO_ORDER = ["continent", "country", "region", "state", "province", "city", "postal", "zip"]


def detect_hierarchies(
    entities: list[Entity],
    graph: RelationshipGraph,
) -> list[Hierarchy]:
    hierarchies: list[Hierarchy] = []
    hierarchies.extend(_time_hierarchies(entities))
    hierarchies.extend(_geo_hierarchies(entities))
    hierarchies.extend(_relationship_hierarchies(graph))
    return hierarchies


def _time_hierarchies(entities: list[Entity]) -> list[Hierarchy]:
    out: list[Hierarchy] = []
    for e in entities:
        td: TimeDimension | None = e.time_dimension
        if td is None:
            continue
        # A single date column implies the standard calendar drill path.
        out.append(Hierarchy(
            name=f"{td.name} Calendar",
            kind="time",
            levels=["Year", "Quarter", "Month", "Day"],
        ))
    return out


def _geo_hierarchies(entities: list[Entity]) -> list[Hierarchy]:
    out: list[Hierarchy] = []
    for e in entities:
        geo = [d for d in e.dimensions if d.kind == "geographic"]
        if len(geo) < 2:
            continue
        ordered = _order_geo(geo)
        if len(ordered) >= 2:
            out.append(Hierarchy(
                name=f"{e.name} Geography",
                kind="geographic",
                levels=ordered,
            ))
    return out


def _relationship_hierarchies(graph: RelationshipGraph) -> list[Hierarchy]:
    return [
        Hierarchy(name=h.name, kind="categorical", levels=h.levels)
        for h in graph.hierarchies
    ]


def _order_geo(dims: list[Dimension]) -> list[str]:
    def rank(d: Dimension) -> int:
        low = d.name.lower()
        for i, token in enumerate(_GEO_ORDER):
            if token in low:
                return i
        return len(_GEO_ORDER)
    return [d.name for d in sorted(dims, key=rank)]
