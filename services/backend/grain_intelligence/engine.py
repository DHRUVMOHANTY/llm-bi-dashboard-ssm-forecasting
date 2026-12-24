"""
Grain analysis engine (Phase 22, slice 4).

``analyze_grain(model)`` chooses the model's primary fact from five signals — metric
importance, measure density, time reachability, relationship centrality, and (negligibly)
row count — and infers a business grain label. Pure function of the SemanticModel +
RelationshipGraph; the row-count signal is weighted ~0 so selection never *depends* on it.

Connector-agnostic: every signal is derived from model metadata and the relationship graph.
"""

from __future__ import annotations

import re
import threading
import weakref

from relationship_engine.models import Cardinality
from semantic_model.models import Entity, MetricType, SemanticModel

from .centrality import relationship_centrality
from .models import FactScore, GrainProfile

_grain_cache: dict[int, tuple] = {}  # id(model) → (weakref.ref | callable, GrainProfile)
_grain_lock = threading.Lock()
_intel_hits = 0
_intel_misses = 0


def intel_stats() -> dict:
    return {"hits": _intel_hits, "misses": _intel_misses,
            "hit_rate": round(_intel_hits / (_intel_hits + _intel_misses), 4)
            if (_intel_hits + _intel_misses) else 0.0}

_SAFE_OUTWARD = {Cardinality.MANY_TO_ONE, Cardinality.ONE_TO_ONE}

# Signal weights. Strategic strength carries the decision (a fact is defined by its strongest
# summable business value, NOT by how many columns it has); density/centrality only refine, and
# are downweighted because a measure-rich CATALOG (DVD Film, AW Product) otherwise out-scores the
# thin transaction fact (Payment) that holds the actual revenue. Row count is a ~0 tiebreak.
_W_IMPORTANCE = 0.45
_W_DENSITY = 0.13
_W_TIME = 0.20
_W_CENTRALITY = 0.12
_W_ROW = 0.0005


# Per-measure strategic weight (mirrors Slice 2 roles, computed from model metadata only).
def _measure_weight(m) -> float:
    if m.is_calculated:
        return 3.0                                   # synthesized Revenue/Cost — the point of the fact
    if m.metric_type is MetricType.ADDITIVE:
        return 2.0 if m.format_hint == "currency" else 1.5
    if m.metric_type is MetricType.SEMI_ADDITIVE:
        return 0.6
    return 0.6                                        # non-additive ratio


def _is_count_measure(m) -> bool:
    return (m.aggregation or "").upper() in ("COUNT", "COUNT_DISTINCT") or "count" in (m.name or "").lower()


def _strategic_strength(e) -> float:
    """A fact's strength = its single STRONGEST strategic measure, not the SUM/COUNT of its columns.
    A transaction fact is defined by a summable business VALUE (revenue, a core volume) — one strong
    measure beats a catalog's pile of per-unit attributes + synthesized entity counts. This is what
    keeps DVD's Payment (Amount) ahead of Film (rental_rate, length, Record Count, …)."""
    best = 0.0
    for m in e.measures:
        if m.is_calculated:
            w = 1.0                                  # synthesized Revenue — the strongest signal
        elif m.metric_type is MetricType.ADDITIVE:
            if _is_count_measure(m):
                w = 0.25                             # vanity/entity count — weak fact signal
            elif m.format_hint == "currency":
                w = 1.0                              # transaction money — the canonical fact value
            else:
                w = 0.7                              # additive volume (Quantity, Points)
        else:
            w = 0.1                                  # per-unit / averageable / ratio = attribute
        best = max(best, w)
    return best


def analyze_grain(model: SemanticModel) -> GrainProfile:
    global _intel_hits, _intel_misses
    mid = id(model)
    with _grain_lock:
        entry = _grain_cache.get(mid)
        if entry is not None:
            wref, cached = entry
            if wref() is model:
                _intel_hits += 1
                return cached
    result = _analyze_grain(model)
    with _grain_lock:
        def _evict(_, _mid=mid):
            _grain_cache.pop(_mid, None)
        try:
            wref = weakref.ref(model, _evict)
        except TypeError:
            wref = lambda: model
        _grain_cache[mid] = (wref, result)
        _intel_misses += 1
    return result


def _analyze_grain(model: SemanticModel) -> GrainProfile:
    facts = [e for e in model.entities if e.role == "fact" and not e.is_view and e.measures]
    if not facts:
        facts = [e for e in model.entities if not e.is_view and e.measures]
    if not facts:
        return GrainProfile(selection_reason="no measure-bearing entity found")

    centrality = relationship_centrality(model)

    # Raw signals. Importance = strongest STRATEGIC measure (not a sum, so a wide catalog can't
    # out-accumulate a thin transaction fact). Density = count of NON-attribute measures (additive,
    # incl counts) — a catalog of per-unit attributes contributes little.
    importance = {e.name: _strategic_strength(e) for e in facts}
    density = {e.name: float(sum(1 for m in e.measures if m.metric_type is MetricType.ADDITIVE))
               for e in facts}
    rows = {e.name: float(e.row_count or 0) for e in facts}
    timev = {e.name: _time_reachability(model, e) for e in facts}

    max_imp = max(importance.values()) or 1.0
    max_den = max(density.values()) or 1.0
    max_row = max(rows.values()) or 1.0

    scored: list[FactScore] = []
    for e in facts:
        imp_n = importance[e.name] / max_imp
        den_n = density[e.name] / max_den
        row_n = rows[e.name] / max_row
        cent = centrality.get(e.name, 0.0)
        score = (_W_IMPORTANCE * imp_n + _W_DENSITY * den_n + _W_TIME * timev[e.name]
                 + _W_CENTRALITY * cent + _W_ROW * row_n)
        scored.append(FactScore(
            entity=e.name, table=e.table, grain_label=grain_label(e, model),
            score=round(score, 4), centrality=round(cent, 4),
            measure_density=round(den_n, 4), metric_importance=round(imp_n, 4),
            time_reachable=round(timev[e.name], 4), row_signal=round(row_n, 4)))

    # Deterministic: highest score, tie-break by name.
    scored.sort(key=lambda s: (-s.score, s.entity))
    best = scored[0]
    best.is_primary = True

    return GrainProfile(
        primary_fact=best.entity, table=best.table, grain_label=best.grain_label,
        centrality_score=best.centrality,
        selection_reason=_reason(best),
        candidates=scored,
    )


# ── business grain label inference ────────────────────────────────────────────────

_LINE_WORDS = r"details?|lines?|items?"


def grain_label(entity: Entity, model: SemanticModel) -> str:
    """Infer a business grain label from the *table* name + structure (not hardcoded).

    The table carries the full multi-word name (``order_details``), which the entity name
    may truncate; it gives a reliable grain without depending on relationship ordering.
    A line/detail/item table → "<header> Line" (header from the table prefix, else a fact
    parent); everything else → the singularized table phrase (Transactions → Transaction)."""
    phrase = _table_phrase(entity.table)
    if re.search(rf"\b({_LINE_WORDS})\b", phrase):
        base = re.sub(rf"\b({_LINE_WORDS})\b.*$", "", phrase).strip()
        if not base:                                  # bare "details" table → use a fact parent
            parent = _parent_entity(model, entity.name)
            base = _table_phrase(_table_of(model, parent)) if parent else phrase
        return f"{_titleize(_singular_phrase(base))} Line".strip()
    return _titleize(_singular_phrase(phrase))


def _parent_entity(model: SemanticModel, entity_name: str) -> str | None:
    """The header this line points to via N:1 — preferring a *fact* parent (Order), since
    inferred relationships add spurious dimension edges that would mislead a 'first wins' pick."""
    fact_parents: list[str] = []
    other_parents: list[str] = []
    for r in model.relationships:
        if (r.is_active and r.from_entity == entity_name
                and r.cardinality in _SAFE_OUTWARD and r.to_entity != entity_name):
            e = model.entity(r.to_entity)
            (fact_parents if (e and e.role == "fact") else other_parents).append(r.to_entity)
    if fact_parents:
        return sorted(fact_parents)[0]
    return sorted(other_parents)[0] if other_parents else None


def _table_of(model: SemanticModel, entity_name: str | None) -> str:
    e = model.entity(entity_name) if entity_name else None
    return e.table if e else (entity_name or "")


def _table_phrase(table: str) -> str:
    """Physical table name → lowercase space-separated word phrase ('order details')."""
    s = re.sub(r"[_\-]+", " ", table)
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)
    return s.lower().strip()


def _singular_phrase(phrase: str) -> str:
    """Singularize the last word of a phrase ('inventory snapshots' → 'inventory snapshot')."""
    words = phrase.split()
    if not words:
        return phrase
    words[-1] = _singular(words[-1])
    return " ".join(words)


# ── time reachability ─────────────────────────────────────────────────────────────

def _time_reachability(model: SemanticModel, entity: Entity) -> float:
    if entity.time_dimension:
        return 1.0
    reachable = _reachable_via_n1(model, entity.table)
    for e in model.entities:
        if e.table in reachable and e.time_dimension:
            return 0.7                                # a spine one or more N:1 hops away
    return 0.0


def _reachable_via_n1(model: SemanticModel, start_table: str) -> set[str]:
    name_to_table = {e.name: e.table for e in model.entities}
    reachable = {start_table}
    changed = True
    while changed:
        changed = False
        for r in model.relationships:
            if not r.is_active or r.cardinality not in _SAFE_OUTWARD:
                continue
            child = name_to_table.get(r.from_entity)
            parent = name_to_table.get(r.to_entity)
            if child in reachable and parent and parent not in reachable:
                reachable.add(parent)
                changed = True
    return reachable


# ── explainability ────────────────────────────────────────────────────────────────

def _reason(s: FactScore) -> str:
    bits = []
    if s.metric_importance >= 0.99:
        bits.append("richest strategic metrics")
    if s.measure_density >= 0.99:
        bits.append("most measures")
    if s.time_reachable >= 1.0:
        bits.append("own time spine")
    elif s.time_reachable > 0:
        bits.append("reachable time spine")
    if s.centrality >= 0.6:
        bits.append("central in the join graph")
    why = ", ".join(bits) or "best combined grain signals"
    return f"'{s.entity}' chosen as the {s.grain_label} grain — {why}."


# ── small string helpers (deterministic) ──────────────────────────────────────────

def _singular(word: str) -> str:
    w = word
    if w.endswith("ies") and len(w) > 3:
        return w[:-3] + "y"
    if w.endswith(("ses", "xes", "ches", "shes")):
        return w[:-2]
    if w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def _titleize(name: str) -> str:
    cleaned = re.sub(r"[_\-]+", " ", name).strip()
    cleaned = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", cleaned)
    return " ".join(w.capitalize() for w in cleaned.split())
