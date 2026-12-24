"""
Fan-trap detection + enforcement (Phase 22, slice 5).

``enforce_fan_safety(plan, model, graph)`` upgrades the old *detect → warn → render*
behaviour to *detect → repair → validate*, else *reject*. It mutates the QueryPlan in
place and returns a :class:`FanAssessment`.

Detection (connector-agnostic, on the QueryPlan):
  A measure lives at its base fact's grain. Aggregating it is only correct over rows
  at-or-coarser than that grain. The fan-safe tables are exactly the base's N:1 ancestors
  (each base row maps to ≤1 of their rows). Any joined table that is NOT an ancestor is a
  finer/sibling grain → an additive/RowExpr/count measure would double-count there.

  Ratios are exempt: a recomposed ratio SUM(num)/SUM(den) inflates numerator and
  denominator by the same fan factor, which cancels — so it stays correct.

Repair (safest valid strategy first):
  * count measure          → COUNT(DISTINCT fact_pk)            (distinct-safe)
  * additive/RowExpr, the fan table is *filter-only* (not grouped)
                           → deduplicate to the fact grain, then SUM   (sub-aggregation)
  * the fan table is a *group-by* dimension (breaking a coarse measure down by a finer
    grain) → cannot allocate without a rule → REJECT (plan.fan_safe = False).
"""

from __future__ import annotations

from grain_intelligence import reachable_via_n1
from metric_engine.models import Additivity, AggregationPlan
from relationship_engine.models import Cardinality, RelationshipBasis
from semantic_model.models import SemanticModel

from query_planner.models import ColumnRef, QueryPlan

from .models import FanAssessment, FanRepair

_SAFE_OUTWARD = {Cardinality.MANY_TO_ONE, Cardinality.ONE_TO_ONE}


def enforce_fan_safety(plan: QueryPlan, model: SemanticModel, graph) -> FanAssessment:
    base = plan.base_table

    # ── Cross-join (cartesian) guard — runs FIRST ───────────────────────────────────────
    # The fan-out logic below reasons about EXISTING joins (and exempts ratios because a fan
    # inflates numerator and denominator by the SAME factor, which cancels). The ABSENCE of a
    # join is a different, worse failure: a table the plan reads with no join path to the base
    # compiles to `FROM a, b` with no ON clause = a CARTESIAN PRODUCT. There the numerator is
    # multiplied by |b| and the denominator by |a| — DIFFERENT factors that do NOT cancel — so
    # the number is meaningless AND the query explodes to |a|×|b| rows (Olist: 3.7B). Reject it.
    if base:
        connected = {base}
        edges = [(s.from_table, s.to_table) for s in plan.joins]
        changed = True
        while changed:
            changed = False
            for a, bb in edges:
                if a in connected and bb not in connected:
                    connected.add(bb); changed = True
                elif bb in connected and a not in connected:
                    connected.add(a); changed = True
        read_tables: set[str] = set()
        for m in plan.measures:
            read_tables |= m.plan.tables()
        read_tables |= {d.table for d in plan.dimensions}
        read_tables |= {f.table for f in plan.filters}
        disconnected = sorted(t for t in read_tables if t and t not in connected)
        if disconnected:
            plan.fan_safe = False
            return _assess(plan, FanAssessment(
                fan_trap_detected=True, fan_safe=False, unsafe_tables=disconnected,
                repair_strategy=FanRepair.REJECT, confidence=1.0,
                detail=(f"cross-join: {', '.join(disconnected)} has no join path to base "
                        f"{base!r} → cartesian product, rejected (a ratio's fan factors do "
                        f"not cancel across an unrelated table)")))

    safe_tables = _trusted_reachable(graph, model, base)  # base + its N:1 ancestors

    # Tables the plan touches beyond the base fact.
    touched: set[str] = set()
    for m in plan.measures:
        touched |= m.plan.tables()
    touched |= {d.table for d in plan.dimensions}
    for s in plan.joins:
        touched |= {s.from_table, s.to_table}
    unsafe = sorted(t for t in touched if t and t not in safe_tables)

    # Which inflatable measures are present?
    counts = [m for m in plan.measures if _is_count(m.plan)]
    additive = [m for m in plan.measures
                if not _is_count(m.plan) and m.additivity is not Additivity.NON_ADDITIVE]
    ratios_present = any(m.additivity is Additivity.NON_ADDITIVE for m in plan.measures)
    inflatable = bool(counts or additive)

    if not unsafe or not inflatable:
        return FanAssessment(fan_trap_detected=False, fan_safe=True)

    grouped_unsafe = sorted(t for t in unsafe if t in {d.table for d in plan.dimensions})

    # Breaking a coarse additive measure down by a finer/sibling grain can't be allocated.
    if grouped_unsafe:
        plan.fan_safe = False
        return _assess(plan, FanAssessment(
            fan_trap_detected=True, fan_safe=False, unsafe_tables=unsafe,
            grouped_unsafe=grouped_unsafe, repair_strategy=FanRepair.REJECT, confidence=1.0,
            detail=(f"additive measure grouped by a finer/sibling grain ({', '.join(grouped_unsafe)})"
                    " would double-count — rejected")))

    # Filter-only fan-out: deduplicate to the fact grain.
    pk = _base_pk(model, base)
    if not pk:
        plan.fan_safe = False
        return _assess(plan, FanAssessment(
            fan_trap_detected=True, fan_safe=False, unsafe_tables=unsafe,
            repair_strategy=FanRepair.REJECT, confidence=1.0,
            detail="no fact primary key available to deduplicate the grain — rejected"))

    # A ratio mixed with additive measures under a fan can't be co-deduped cleanly.
    if ratios_present and additive:
        plan.fan_safe = False
        return _assess(plan, FanAssessment(
            fan_trap_detected=True, fan_safe=False, unsafe_tables=unsafe,
            repair_strategy=FanRepair.REJECT, confidence=0.9,
            detail="ratio and additive measures share a fan-out join — rejected for safety"))

    strategy = FanRepair.NONE
    # Counts → distinct-safe on the fact PK.
    for m in counts:
        m.plan = AggregationPlan.agg("COUNT_DISTINCT", base, pk[0])
        strategy = FanRepair.DISTINCT_SAFE
    # Additive / RowExpr → sub-aggregation (dedupe to the fact grain before summing).
    if additive:
        plan.dedupe_keys = [ColumnRef(table=base, column=c) for c in pk]
        strategy = FanRepair.SUB_AGGREGATION

    plan.fan_safe = True
    return _assess(plan, FanAssessment(
        fan_trap_detected=True, fan_safe=True, unsafe_tables=unsafe, repair_applied=True,
        repair_strategy=strategy, confidence=0.9,
        detail="deduplicated to the fact grain before aggregating (symmetric aggregate)"))


# ── helpers ───────────────────────────────────────────────────────────────────────

def _assess(plan: QueryPlan, a: FanAssessment) -> FanAssessment:
    plan.fan_assessment = a.as_dict()
    if a.repair_strategy is FanRepair.REJECT:
        plan.warnings.append(f"fan-trap: {a.detail}")
    return a


def _trusted_reachable(graph, model: SemanticModel, base_table: str) -> set[str]:
    """Tables reachable from ``base_table`` via N:1 along **authoritative** edges.

    Fan-safety must not be fooled by spurious inferred joins: value-overlap inference can
    assert a phantom ``Orders → Products`` N:1 (overlapping integer IDs) that would make a
    real fan-out look safe. So when the source declares foreign keys, we trust only those;
    only a source with no declared FKs at all falls back to the inferred graph (best-effort,
    same basis the selectors already use)."""
    declared = [r for r in graph.relationships
                if r.is_active and r.basis is RelationshipBasis.DECLARED_FK]
    if not declared:
        return reachable_via_n1(model, base_table)        # no FKs declared → best-effort

    edges = [r for r in declared if r.cardinality in _SAFE_OUTWARD]
    reachable = {base_table}
    changed = True
    while changed:
        changed = False
        for r in edges:
            if r.from_table in reachable and r.to_table not in reachable:
                reachable.add(r.to_table)
                changed = True
    return reachable


def _is_count(p: AggregationPlan) -> bool:
    return p.kind == "agg" and p.func in ("COUNT", "COUNT_DISTINCT")


def _base_pk(model: SemanticModel, table: str) -> list[str]:
    e = model.entity(table)
    return list(e.primary_key) if e and e.primary_key else []
