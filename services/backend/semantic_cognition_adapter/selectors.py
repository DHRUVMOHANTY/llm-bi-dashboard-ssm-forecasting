"""
Deterministic, GRAIN-AWARE focus selection — what to reason about.

Enterprise sources (a real Northwind, a warehouse) have many *facts* at different
grains plus a pile of SQL views. Naively picking "the top additive measures across
all entities" and "the low-cardinality dimensions across all entities" produces
incoherent analytics: Quantity (Order Details) sliced by Contact Title (Customers)
when the two don't even share a join path → empty charts, fan-out inflation, and
nonsense narratives.

This module fixes that at the single shared choke point every surface (dashboards,
findings, presentations, memos, forecasting) routes through:

  1. pick ONE **primary fact** — a real base table (never a view), preferring the
     transactional grain that can reach a time spine;
  2. offer only **that fact's measures** (so a KPI total is honest at its own grain);
  3. offer only dimensions on tables **reachable from the fact via N:1 (child→parent)
     joins** — by construction every fact row maps to exactly one dimension value, so
     SUM never fans out. No correctness warnings needed; the shape is safe.

Pure functions of the model → reproducible reasoning. Public signatures are unchanged
so every existing caller benefits without modification.
"""

from __future__ import annotations

from metric_engine.models import Additivity, MetricCatalog
from relationship_engine.models import Cardinality
from semantic_model.models import Entity, SemanticModel

# Cardinalities that are SAFE to traverse outward (fact/child → dimension/parent):
# each child row points at exactly one parent, so an additive measure can't double-count.
_SAFE_OUTWARD = {Cardinality.MANY_TO_ONE, Cardinality.ONE_TO_ONE}


# ── grain anchor ────────────────────────────────────────────────────────────────

def primary_fact(model: SemanticModel) -> Entity | None:
    """The single coherent grain the whole analysis hangs off.

    Delegates to the grain intelligence engine (Phase 22 slice 4), which scores facts by
    metric importance + measure density + time reachability + relationship centrality
    (row count is a negligible tiebreak). Returns the chosen fact Entity, or None."""
    from grain_intelligence import analyze_grain  # local import avoids any load-order cycle

    profile = analyze_grain(model)
    return model.entity(profile.primary_fact) if profile.primary_fact else None


def _reachable_tables(model: SemanticModel, fact_table: str) -> set[str]:
    """Tables joinable from ``fact_table`` following only N:1 / 1:1 hops (no fan-out).

    Relationships are stored entity→entity; we resolve names to tables and walk the
    'many → one' direction so the closure is exactly the set of dimension tables a
    fact row maps into uniquely (fact → dim → snowflaked dim).
    """
    name_to_table = {e.name: e.table for e in model.entities}
    reachable = {fact_table}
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


# Date columns that describe an *attribute* of a thing, not an event on the timeline —
# trending a sales measure by someone's birth date is meaningless.
_ATTRIBUTE_DATE_TOKENS = ("birth", "dob", "born", "hire", "joined", "expir", "expiry")
# Dates that mark a DEADLINE / SLA / forecast target, not when the business event happened.
# Trending revenue by a shipping deadline or an estimated-delivery date is wrong — the real
# timeline is the transaction date. These lose to any genuine date, even one on a dimension.
_DEADLINE_DATE_TOKENS = ("limit", "due", "deadline", "estimated", "expected", "target", "sla")
# Positive signal of the actual transaction/event moment — used only as a final tiebreak.
_EVENT_DATE_TOKENS = ("purchase", "order", "sale", "sold", "transaction", "invoice", "created",
                      "creation", "placed", "booked", "booking", "paid", "payment", "occurred")


def _time_in(model: SemanticModel, tables: set[str]) -> str | None:
    """The best **event** time dimension on one of ``tables``.

    Ranked so a real transaction date wins over an SLA/deadline date (Olist's
    ``order_purchase_timestamp`` over ``shipping_limit_date``) and over a dimension attribute
    date (Employees.Birth Date). A deadline date is deprioritized below ANY genuine date even
    if it sits on the fact; among genuine dates, fact-role still wins (preserves prior picks).
    """
    cands = [
        e for e in model.entities
        if e.table in tables and e.time_dimension
    ]
    if not cands:
        return None

    def _rank(e: Entity) -> tuple:
        low = e.time_dimension.name.lower()
        is_attribute = any(tok in low for tok in _ATTRIBUTE_DATE_TOKENS)
        is_deadline = any(tok in low for tok in _DEADLINE_DATE_TOKENS)
        is_event = any(tok in low for tok in _EVENT_DATE_TOKENS)
        # not-attribute and not-deadline come first (drop SLA/birth dates), THEN fact-role
        # (preserves every prior choice where no deadline date competes), THEN event-name tiebreak.
        return (not is_attribute, not is_deadline, e.role == "fact", is_event, e.name)

    best = max(cands, key=_rank)
    # An attribute date (Birth/Hire/Expiry) is never a valid timeline — trending a measure along it
    # is meaningless even when it sits on the chosen fact. Return None (no spine) rather than it.
    low = best.time_dimension.name.lower()
    if any(tok in low for tok in _ATTRIBUTE_DATE_TOKENS):
        return None
    return best.time_dimension.name


def coherent_focus(
    model: SemanticModel, measures: list[str] | None, dimensions: list[str] | None
) -> tuple[list[str], list[str]]:
    """Constrain a prompt-resolved focus to the primary fact's grain.

    A greedy text match can pull measures off several facts (Northwind's "price" hits
    both Order Detail and Product) and descriptive/unreachable dimensions ("Customer
    Desc") — which mix grains and yield empty joins. Keep only measures on the primary
    fact (+ derived) and dimensions reachable via N:1 that aren't descriptive. Empty
    inputs pass through (auto-selection fills in)."""
    fact = primary_fact(model)
    if fact is None:
        return list(measures or []), list(dimensions or [])
    reachable = _reachable_tables(model, fact.table)
    m_table = {m.name: (m.ref.table if m.ref else None) for m in model.all_measures()}
    derived_names = {m.name for m in model.derived_metrics}
    dim_index = {d.name: d for d in model.all_dimensions()}

    keep_m = [
        m for m in (measures or [])
        if m_table.get(m) == fact.table or m in derived_names  # primary-fact measures + derived
    ]
    keep_d = [
        d for d in (dimensions or [])
        if (dd := dim_index.get(d)) is not None
        and dd.kind != "descriptive" and dd.ref.table in reachable
    ]
    return keep_m, keep_d


# ── public selectors (signatures unchanged) ─────────────────────────────────────

def focus_measures(model: SemanticModel, catalog: MetricCatalog, limit: int = 3) -> list[str]:
    """
    The primary fact's measures, **ranked by business importance** (Phase 22 slice 2):
    headline strategic metric (Revenue) → secondary (ratios, key volumes) → supporting
    (per-unit, raw ratios). Role-based, never name-based, so it generalizes across any DB.
    Falls back to the legacy ordering only when no fact can be identified.
    """
    from metric_intelligence import build_metric_ranking  # local import avoids cycle

    fact = primary_fact(model)
    if fact is None:
        return _legacy_measures(model, catalog, limit)

    ranking = build_metric_ranking(model, catalog)
    ordered = ranking.ranked_for_fact(fact.name)
    if not ordered:  # attribution miss → rank the fact's own measures directly
        ordered = ranking.rank([m.name for m in fact.measures])
    if not ordered:
        ordered = [m.name for m in fact.measures]
    return ordered[:limit]


_IDENTIFIER_DIM_PATTERNS = (
    "first name", "firstname", "last name", "lastname", "full name", "fullname",
    "postal", "zip", "uuid", "guid", "row id", "rowid", "email", "phone",
    "address", "ssn", "passport", "username", "user name",
)


def is_identifier_dim(name: str) -> bool:
    """Dataset-agnostic: True if `name` is an identifier / free-text field that carries no
    executive meaning as a grouping dimension (first/last name, postal/zip, uuid, raw id)."""
    n = (name or "").lower().strip()
    if any(p in n for p in _IDENTIFIER_DIM_PATTERNS):
        return True
    return n == "id" or n.endswith(" id") or n.endswith("_id")


def focus_dimensions(model: SemanticModel, limit: int = 3) -> list[str]:
    """High-quality slice-bys reachable from the primary fact via N:1 joins, ranked so the
    **closest** (fewest join hops) and **highest-quality** dimensions lead (Phase 22 slice 4
    reachability polish). Fan-out-safe by construction; low-quality dims are skipped."""
    from grain_intelligence import reachable_via_n1
    from semantic_validation.dimension_quality import score_dimension

    fact = primary_fact(model)
    hops = _reachable_hops(model, fact.table) if fact else None

    candidates: list[tuple[float, str]] = []         # (-effective_score, name)
    seen: set[str] = set()
    for d in model.all_dimensions():
        if d.kind not in ("categorical", "geographic") or d.is_high_cardinality:
            continue
        if is_identifier_dim(d.name):
            continue                                 # identifiers/free-text are never insights
        if hops is not None and d.ref.table not in hops:
            continue                                 # not reachable from the fact (fan-safe)
        quality = score_dimension(d)
        if quality < 0.30:
            continue                                 # don't surface nonsense breakdowns
        if d.name in seen:
            continue
        seen.add(d.name)
        hop = hops.get(d.ref.table, 9) if hops else 0
        # Blend quality with a small per-hop proximity penalty: a high-quality far dim
        # still beats a mediocre close one, but proximity breaks near-ties (closest first).
        effective = quality - 0.12 * hop
        candidates.append((-effective, d.name))

    candidates.sort()
    ordered = [name for _, name in candidates]
    # Drill awareness (Phase 22 slice 8): group a drill parent with its child so breakdowns
    # prefer coherent paths (Country ▸ Region ▸ City) over unrelated jumps. The graph (for
    # entity drills) isn't available here; geo/time drills need only the model.
    from drill_intelligence import apply_drill_order
    return apply_drill_order(model, None, ordered)[:limit]


def _reachable_hops(model: SemanticModel, start_table: str) -> dict[str, int]:
    """Table → fewest N:1 hops from ``start_table`` (0 = the fact itself). Fan-safe only."""
    name_to_table = {e.name: e.table for e in model.entities}
    hops = {start_table: 0}
    changed = True
    while changed:
        changed = False
        for r in model.relationships:
            if not r.is_active or r.cardinality not in _SAFE_OUTWARD:
                continue
            child = name_to_table.get(r.from_entity)
            parent = name_to_table.get(r.to_entity)
            if child in hops and parent and parent not in hops:
                hops[parent] = hops[child] + 1
                changed = True
    return hops


def primary_time_dimension(model: SemanticModel) -> str | None:
    """The time spine to trend along: the primary fact's own time dimension, else a time
    dimension on any table reachable from it via N:1 (e.g. Order Details → Orders.Order Date)."""
    fact = primary_fact(model)
    if fact is not None:
        # Rank across ALL reachable tables INCLUDING the fact's own (reachable set starts with it),
        # so a genuine transaction date wins over the fact's own SLA/deadline date (Olist picks
        # Orders.order_purchase_timestamp over order_items.shipping_limit_date) or attribute date.
        # _time_in already considers the fact's own table (it's in the reachable set) and rejects
        # attribute/deadline dates, so we do NOT fall back onto fact.time_dimension here — that would
        # re-introduce the very date it just refused (AW Customer's Birth Date).
        reached = _time_in(model, _reachable_tables(model, fact.table))
        if reached:
            return reached
    # Legacy fallback — but never fall back onto an attribute/deadline date (Birth Date, Estimated
    # Delivery): trending a measure along it is meaningless, so None (no spine) is the honest answer.
    def _bad_spine(name: str) -> bool:
        low = name.lower()
        return any(t in low for t in _ATTRIBUTE_DATE_TOKENS + _DEADLINE_DATE_TOKENS)

    for e in model.entities:
        if e.role == "fact" and e.time_dimension and not e.is_view \
                and not _bad_spine(e.time_dimension.name):
            return e.time_dimension.name
    for e in model.entities:
        if e.time_dimension and not _bad_spine(e.time_dimension.name):
            return e.time_dimension.name
    return None


# ── legacy fallback (no identifiable fact) ───────────────────────────────────────

def _legacy_measures(model: SemanticModel, catalog: MetricCatalog, limit: int) -> list[str]:
    additive_currency: list[str] = []
    additive_other: list[str] = []
    for e in model.entities:
        if e.role != "fact" or e.is_view:
            continue
        for m in e.measures:
            d = catalog.get(m.name)
            if d is None or d.additivity is not Additivity.FULLY_ADDITIVE:
                continue
            (additive_currency if m.format_hint == "currency" else additive_other).append(m.name)
    ordered: list[str] = []
    for name in [*additive_currency, *additive_other]:
        if name not in ordered:
            ordered.append(name)
    return ordered[:limit]
