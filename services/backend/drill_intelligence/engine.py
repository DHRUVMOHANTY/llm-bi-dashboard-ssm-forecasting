"""
Drill-path detection (Phase 22, slice 8).

``detect_drill_paths(model, graph)`` derives the analytical drill hierarchies:

  * **Entity drills** — snowflake chains of *labelled* entities joined by declared N:1
    FKs, parent (coarse) → child (fine): Category ▸ Product, Region ▸ Territory. The level
    at each step is the entity's best label dimension (Category Name, Product Name).
  * **Geographic drills** — Country ▸ Region ▸ City within an entity (reuses the model's
    detected geo hierarchies).
  * **Time drills** — Year ▸ Quarter ▸ Month ▸ Day for each date role (Slice 6 role-playing
    dates each get an independent calendar).

``apply_drill_order`` reorders a candidate breakdown list so a parent is immediately
followed by its child — so dashboards/findings prefer Revenue by Category ▸ Product over
unrelated dimension jumps. All deterministic; connector-agnostic.
"""

from __future__ import annotations

import re
import threading
import weakref

from relationship_engine.models import Cardinality, RelationshipBasis
from semantic_model.models import Entity, SemanticModel

from .models import DrillKind, DrillPath

# id(model) → (weakref.ref | callable, dict{graph_id_or_None → list[DrillPath]})
# Inner dict covers graph=None (geo+time) and graph=<bundle.graph> (all drills).
# weakref finalizer auto-evicts on model GC; id() guard prevents stale id reuse hits.
_drill_cache: dict[int, tuple] = {}
_drill_lock = threading.Lock()
_intel_hits = 0
_intel_misses = 0


def intel_stats() -> dict:
    return {"hits": _intel_hits, "misses": _intel_misses,
            "hit_rate": round(_intel_hits / (_intel_hits + _intel_misses), 4)
            if (_intel_hits + _intel_misses) else 0.0}

# Tokens that mark a dimension as an entity's natural label, best → worst.
_LABEL_TOKENS = ("name", "title", "description", "label")


def detect_drill_paths(model: SemanticModel, graph=None) -> list[DrillPath]:
    """All drill hierarchies: entity (snowflake), geographic, and per-date-role calendars.

    ``graph`` is required for entity drills (declared FKs); geo/time drills need only the
    model, so callers without a graph still get those."""
    global _intel_hits, _intel_misses
    mid = id(model)
    gkey = id(graph) if graph is not None else None
    with _drill_lock:
        entry = _drill_cache.get(mid)
        if entry is not None:
            wref, by_graph = entry
            if wref() is model and gkey in by_graph:
                _intel_hits += 1
                return by_graph[gkey]
    entity = _entity_drills(model, graph) if graph is not None else []
    result = entity + _geo_drills(model) + _time_drills(model)
    # Never offer a drill into an identifier / free-text level (Customer First Name, Postal Code).
    try:
        from semantic_cognition_adapter.selectors import is_identifier_dim
        result = [p for p in result
                  if not any(is_identifier_dim(lv) for lv in (getattr(p, "levels", None) or []))]
    except Exception:
        pass
    with _drill_lock:
        existing = _drill_cache.get(mid)
        if existing is not None and existing[0]() is model:
            existing[1][gkey] = result
        else:
            def _evict(_, _mid=mid):
                _drill_cache.pop(_mid, None)
            try:
                wref = weakref.ref(model, _evict)
            except TypeError:
                wref = lambda: model
            _drill_cache[mid] = (wref, {gkey: result})
        _intel_misses += 1
    return result


def drill_paths_for(model: SemanticModel, graph, dimension: str) -> DrillPath | None:
    """The drill path a breakdown dimension belongs to (so a surface can offer its child)."""
    for p in detect_drill_paths(model, graph):
        if dimension in p.levels:
            return p
    return None


def apply_drill_order(model: SemanticModel, graph, names: list[str]) -> list[str]:  # graph may be None
    """Reorder breakdown candidates so drill members group (parent → child, coarse → fine),
    anchored at the best-ranked member of each path; unrelated dims keep their order."""
    member: dict[str, tuple[int, int]] = {}     # dim → (path_id, level_index)
    for pid, path in enumerate(detect_drill_paths(model, graph)):
        if path.kind is DrillKind.TIME:
            continue                            # time is a separate axis, not a slice-by
        for idx, lvl in enumerate(path.levels):
            member.setdefault(lvl, (pid, idx))

    rank = {n: i for i, n in enumerate(names)}

    def group_anchor(name: str) -> float:
        pid = member.get(name, (None,))[0]
        if pid is None:
            return rank[name]
        present = [n for n in names if member.get(n, (None,))[0] == pid]
        return min(rank[m] for m in present)

    def key(name: str):
        if name in member:
            return (group_anchor(name), 0, member[name][1])   # within a path: by level
        return (rank[name], 1, 0)

    return sorted(names, key=key)


# ── entity drills ──────────────────────────────────────────────────────────────────

def _entity_drills(model: SemanticModel, graph) -> list[DrillPath]:
    label = {e.name: lbl for e in model.entities if (lbl := _label_dim(e))}
    # parent (coarse) → children (fine), among labelled entities, via declared N:1.
    children: dict[str, list[str]] = {}
    has_parent: set[str] = set()
    seen: set[tuple[str, str]] = set()
    for r in graph.relationships:
        if (not r.is_active or r.basis is not RelationshipBasis.DECLARED_FK
                or r.cardinality is not Cardinality.MANY_TO_ONE):
            continue
        child_e, parent_e = model.entity(r.from_table), model.entity(r.to_table)
        if child_e is None or parent_e is None or child_e.name == parent_e.name:
            continue
        cn, pn = child_e.name, parent_e.name
        if cn not in label or pn not in label or (pn, cn) in seen:
            continue
        seen.add((pn, cn))
        children.setdefault(pn, []).append(cn)
        has_parent.add(cn)

    paths: list[DrillPath] = []
    roots = [p for p in children if p not in has_parent]
    for root in sorted(roots):
        for chain in _chains(root, children):
            if len(chain) >= 2:
                paths.append(DrillPath(
                    name=f"{chain[0]} ▸ {chain[-1]}", kind=DrillKind.ENTITY,
                    levels=[label[e] for e in chain], entities=chain, confidence=1.0))
    return paths


def _chains(node: str, children: dict[str, list[str]]) -> list[list[str]]:
    kids = children.get(node)
    if not kids:
        return [[node]]
    out: list[list[str]] = []
    for kid in sorted(kids):
        for tail in _chains(kid, children):
            out.append([node, *tail])
    return out


def _label_dim(entity: Entity) -> str | None:
    """The dimension that names this entity (Category Name, Product Name). A name/title label
    is the right level even when high-cardinality — that's exactly the *fine* end of a drill
    (you expand a Category into its many Products). Falls back to a low-card categorical."""
    dims = entity.dimensions
    for tok in _LABEL_TOKENS:
        for d in dims:
            col = _norm(d.ref.column if d.ref else d.name)
            if tok in col:
                return d.name
    for d in dims:
        if d.kind in ("categorical", "geographic") and not d.is_high_cardinality:
            return d.name
    return None


# ── geographic + time drills (reuse the model's detected hierarchies) ──────────────

def _geo_drills(model: SemanticModel) -> list[DrillPath]:
    return [
        DrillPath(name=h.name, kind=DrillKind.GEOGRAPHIC, levels=list(h.levels), confidence=0.9)
        for h in model.hierarchies if h.kind == "geographic" and len(h.levels) >= 2
    ]


def _time_drills(model: SemanticModel) -> list[DrillPath]:
    out: list[DrillPath] = []
    for td in model.all_time_dimensions():
        out.append(DrillPath(
            name=f"{td.name} Calendar", kind=DrillKind.TIME,
            levels=["Year", "Quarter", "Month", "Day"], time_dimension=td.name, confidence=1.0))
    return out


def _norm(name: str) -> str:
    s = re.sub(r"[_\-]+", " ", name)
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)
    return s.lower().strip()
