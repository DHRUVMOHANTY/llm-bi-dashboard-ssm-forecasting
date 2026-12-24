"""
Metric ranking engine (Phase 22, slice 2).

``build_metric_ranking(model, catalog)`` is a pure function of the semantic model +
metric catalog. It classifies each measure's role from *metadata only* (additivity,
format, calculated/derived flags, snapshot semantics — never the measure's name),
scores its importance by role + a small dependency-centrality nudge, and splits each
fact into headline / secondary / supporting measures.

Determinism: same model → same ranking, so KPI order, chart priority, the stat-climax
slide, and narrative weighting are all reproducible and explainable.
"""

from __future__ import annotations

import threading
import weakref

from metric_engine.models import Additivity, MetricCatalog
from semantic_model.models import Measure, SemanticModel

from .models import (
    ROLE_TIER_SCORE,
    FactMetrics,
    MetricProfile,
    MetricRanking,
    MetricRole,
)

# Per-model-object cache so every caller (builder, selectors, connectors, studio)
# pays the ranking cost at most once per ModelBundle lifetime (~900 s).
#
# Keyed by id(model) — stable while the ModelBundle holds a reference to the model.
# A weakref finalizer auto-evicts the entry when the model is GC'd so we don't leak
# stale results into a future model that happens to reuse the same object address.
# (Pydantic BaseModel is not hashable, so WeakKeyDictionary is not usable here.)
_ranking_cache: dict[int, tuple] = {}  # id(model) → (weakref.ref | callable, MetricRanking)
_ranking_lock = threading.Lock()
_intel_hits = 0
_intel_misses = 0


def intel_stats() -> dict:
    return {"hits": _intel_hits, "misses": _intel_misses,
            "hit_rate": round(_intel_hits / (_intel_hits + _intel_misses), 4)
            if (_intel_hits + _intel_misses) else 0.0}

# Snapshot/level semantics → inventory role (mirrors the metric engine's snapshot list).
_INVENTORY_TOKENS = (
    "stock", "in stock", "on order", "reorder", "on hand", "inventory", "balance",
    "level", "backlog", "outstanding", "headcount",
)

# ── Phase 42 business-value vocabulary (ranking nudges only — role classification stays
# metadata-only above; these adjust IMPORTANCE so the right metric leads, the way a BI modeler
# designates a primary measure). ────────────────────────────────────────────────────────────
# Executive metrics — the things leadership actually steers by. A volume/currency measure whose
# name matches these is promoted so it outranks vanity entity counts (e.g. F1 Points > Race Count).
_EXEC_METRIC_TOKENS = (
    "revenue", "sales", "gmv", "turnover", "amount", "profit", "margin", "income", "gross",
    "net", "spend", "points", "wins", "goals", "score total", "bookings", "orders", "rentals",
    "subscriptions", "payments", "arr", "mrr", "ltv", "bookings", "deals",
    # Phase 44 — domain value metrics leadership steers by outside retail/sales (telecom billed
    # revenue, insurance premiums/claims, healthcare claims, energy consumption, ops throughput).
    "charges", "charge", "premium", "premiums", "claims", "claim", "consumption", "generation",
    "throughput", "revenue charges",
)
# Counts of CORE COMMERCIAL entities are legitimate executive KPIs and keep COUNT tier-2.
_CORE_ENTITY_COUNT_TOKENS = (
    "customer", "order", "product", "user", "account", "subscriber", "member", "transaction",
    "invoice", "payment", "booking", "rental", "sale", "shipment", "lead", "deal", "ticket",
    "session", "visitor", "patient", "student", "employee", "store", "item", "unit", "client",
)
_EXEC_BOOST = 26.0          # lifts an exec-named volume above a vanity count
_VANITY_COUNT_SCORE = 44.0  # below OPERATIONAL_VOLUME (48): a structural/reference count never leads
_OFF_FACT_PENALTY = 34.0    # currency/volume sitting on a catalog/dimension (Product Cost) is a
#                             per-unit attribute, not a transaction total → demote out of headline.


def _name_has(name: str, tokens) -> bool:
    n = " " + (name or "").lower() + " "
    return any((" " + t + " ") in n or n.strip().endswith(t) or n.strip().startswith(t)
               for t in tokens)


def _is_executive_metric(name: str) -> bool:
    return _name_has(name, _EXEC_METRIC_TOKENS)


def _is_core_entity_count(name: str) -> bool:
    return _name_has(name, _CORE_ENTITY_COUNT_TOKENS)


def build_metric_ranking(model: SemanticModel, catalog: MetricCatalog) -> MetricRanking:
    global _intel_hits, _intel_misses
    mid = id(model)
    with _ranking_lock:
        entry = _ranking_cache.get(mid)
        if entry is not None:
            wref, cached = entry
            if wref() is model:
                _intel_hits += 1
                return cached
    result = _build_metric_ranking(model, catalog)
    with _ranking_lock:
        def _evict(_, _mid=mid):
            _ranking_cache.pop(_mid, None)
        try:
            wref = weakref.ref(model, _evict)
        except TypeError:
            wref = lambda: model
        _ranking_cache[mid] = (wref, result)
        _intel_misses += 1
    return result


def _build_metric_ranking(model: SemanticModel, catalog: MetricCatalog) -> MetricRanking:
    by_name = {m.name: m for m in model.all_measures()}
    derived_names = {m.name for m in model.derived_metrics}
    dependents = _dependent_counts(model)
    has_time = any(e.time_dimension for e in model.entities)
    # The entity that *owns* each measure (whose list it's in). Authoritative for attribution:
    # a count's FK column may sit on a parent table, but the measure belongs to the fact it
    # was synthesized onto, so it must rank with that fact (Phase 22 slice 6.5).
    owner = {m.name: e.name for e in model.entities for m in e.measures}

    # Phase 42 FIX 1: the primary fact (business-activity table) anchors ranking. A currency/volume
    # measure that does NOT live on it (a catalog attribute like Product Cost on the Products
    # dimension) is a per-unit attribute, not a transaction total, and must not headline.
    ent_by_name = {e.name: e for e in model.entities}
    try:
        from grain_intelligence import analyze_grain
        primary_fact = analyze_grain(model).primary_fact
    except Exception:
        primary_fact = None
    primary_ent = ent_by_name.get(primary_fact or "")
    primary_rows = (getattr(primary_ent, "row_count", 0) or 0) if primary_ent else 0

    # Phase 43C: domain KPI library — a confident domain (model.enrichment) nudges a measure
    # whose concept is one of the domain's preferred KPIs (GMV for a marketplace, Points for a
    # league). Reinforces the structural ranking to ORDER peers; never rescues catalog/vanity
    # metrics (the demotions below still cap via min()). Absent/generic enrichment → 0 boost.
    enrichment = getattr(model, "enrichment", None)
    try:
        from semantic_enrichment import domain_kpi_boost
        from semantic_enrichment.kpi_library import _PRIMARY_BOOST
    except Exception:
        domain_kpi_boost = lambda *_: 0.0
        _PRIMARY_BOOST = 14.0
    # A "catalog" owner = a reference/dimension table whose money columns are per-unit attributes
    # (Product Cost, Unit Price), not transaction totals. Signal: NOT the primary fact, has no
    # time spine of its own, AND is either much smaller than the primary fact (a lookup table:
    # Products=293 vs Sales=56k) or not structurally a fact. The size test distinguishes a small
    # catalog from a large secondary transaction fact (Olist order_payments=100k ≈ items=112k).
    def _is_catalog_owner(ent_name: str | None) -> bool:
        e = ent_by_name.get(ent_name or "")
        if e is None or e.name == primary_fact:
            return False
        if e.time_dimension is not None:
            return False
        small = primary_rows > 0 and (e.row_count or 0) < 0.30 * primary_rows
        return small or e.role != "fact"

    profiles: list[MetricProfile] = []
    for measure in by_name.values():
        mdef = catalog.get(measure.name)
        if mdef is None:
            continue
        role = _classify(measure, mdef, derived_names)
        tier, base = ROLE_TIER_SCORE[role]
        is_derived = bool(measure.expression) or measure.name in derived_names
        nudge = (2.0 if measure.is_calculated else (1.0 if is_derived else 0.0))
        nudge += min(dependents.get(measure.name, 0), 3)  # centrality: more dependents = more central
        fact_entity = owner.get(measure.name) or _fact_of(measure, model, by_name, depth=0)
        score = base + nudge

        # FIX 5 — vanity suppression: a COUNT_DISTINCT of a non-core/structural entity (Circuit,
        # Language, Territory, Supplier, Category…) is reference trivia, not a KPI. Demote it below
        # OPERATIONAL_VOLUME so it can never headline when a real metric exists. Core commercial
        # counts (Customer/Order/Product…) keep COUNT tier-2, and the fact-grain Record Count
        # (aggregation COUNT, not COUNT_DISTINCT) stays a legitimate activity count.
        is_distinct_count = bool(mdef.plan and mdef.plan.func == "COUNT_DISTINCT")
        is_vanity_count = (role is MetricRole.COUNT and is_distinct_count
                           and not _is_core_entity_count(measure.name))
        if is_vanity_count:
            tier, score = 3, min(score, _VANITY_COUNT_SCORE)

        # FIX 2 — executive promotion: a volume/currency measure named like a thing leadership
        # steers by (Revenue/GMV/Profit/Points/Wins/Orders…) is lifted to tier ≤2 so it leads.
        if role in (MetricRole.OPERATIONAL_VOLUME, MetricRole.CURRENCY_ADDITIVE,
                    MetricRole.DERIVED_STRATEGIC) and _is_executive_metric(measure.name):
            score += _EXEC_BOOST
            tier = min(tier, 2)

        # Phase 43C — domain KPI nudge: order domain-preferred peers (GMV/Points/Rating) without
        # rescuing junk. NEVER applied to a vanity count — the Phase 42 demotion of a structural
        # COUNT_DISTINCT (Circuit/Language/Supplier) is authoritative and must survive enrichment.
        # The tier lift is reserved for a genuine OPERATIONAL_VOLUME that's the domain's lead KPI
        # (e.g. F1 Points), so the headline metric for a non-currency domain can reach the exec row.
        # COUNT is excluded: a Record/Customer Count already has its own core/vanity ranking and is
        # not a "volume" KPI — boosting it as the domain's quantity concept wrongly lifts counts
        # above a strategic ratio (Margin %). The boost targets genuine value/volume/performance.
        dboost = domain_kpi_boost(enrichment, measure.name)
        if dboost and not is_vanity_count and role not in (
                MetricRole.PER_UNIT, MetricRole.RATIO_RAW, MetricRole.OTHER, MetricRole.COUNT):
            score += dboost
            if role is MetricRole.OPERATIONAL_VOLUME and dboost >= _PRIMARY_BOOST:
                tier = min(tier, 2)

        # FIX 1/3 — grain-aware off-fact demotion: a money/volume measure on a catalog/dimension
        # table is a per-unit attribute, not a transaction total. Push it out of the headline.
        if role in (MetricRole.CURRENCY_ADDITIVE, MetricRole.OPERATIONAL_VOLUME) \
                and _is_catalog_owner(fact_entity):
            score = min(score, ROLE_TIER_SCORE[MetricRole.PER_UNIT][1])
            tier = max(tier, 4)

        headline_candidate = role in (MetricRole.DERIVED_STRATEGIC, MetricRole.CURRENCY_ADDITIVE) \
            and not _is_catalog_owner(fact_entity)
        forecast_target = has_time and role in (
            MetricRole.DERIVED_STRATEGIC, MetricRole.CURRENCY_ADDITIVE,
            MetricRole.OPERATIONAL_VOLUME) and not _is_catalog_owner(fact_entity)
        profiles.append(MetricProfile(
            name=measure.name, role=role, tier=tier,
            importance_score=round(score, 2),
            derived=is_derived, is_calculated=measure.is_calculated,
            headline_candidate=headline_candidate,
            forecast_target=forecast_target, fact_entity=fact_entity,
            format_hint=mdef.format_hint,
        ))

    facts = _split_facts(profiles, model)
    return MetricRanking(profiles=profiles, facts=facts)


# ── role classification (metadata only) ──────────────────────────────────────────

def _classify(measure: Measure, mdef, derived_names: set[str]) -> MetricRole:
    is_calc = measure.is_calculated
    is_derived = bool(measure.expression) or measure.name in derived_names
    func = mdef.plan.func if mdef.plan else None
    if func in ("COUNT", "COUNT_DISTINCT"):
        return MetricRole.COUNT

    if mdef.additivity is Additivity.NON_ADDITIVE:
        # A derived ratio (Margin %) is strategic; a stored ratio column (Discount) is not.
        return MetricRole.RATIO if (is_derived or is_calc) else MetricRole.RATIO_RAW

    if mdef.additivity is Additivity.FULLY_ADDITIVE:
        if is_calc or is_derived:
            return MetricRole.DERIVED_STRATEGIC
        if mdef.format_hint == "currency":
            return MetricRole.CURRENCY_ADDITIVE
        return MetricRole.OPERATIONAL_VOLUME

    if mdef.additivity is Additivity.SEMI_ADDITIVE:
        return MetricRole.INVENTORY_LEVEL if _is_inventory(measure) else MetricRole.PER_UNIT

    return MetricRole.OTHER


def _is_inventory(measure: Measure) -> bool:
    text = (measure.name + " " + (measure.ref.column if measure.ref else "")).lower()
    return any(tok in text for tok in _INVENTORY_TOKENS)


# ── fact attribution ──────────────────────────────────────────────────────────────

def _fact_of(measure: Measure, model: SemanticModel, by_name, depth: int) -> str | None:
    if depth > 6:
        return None
    if measure.ref:
        e = model.entity(measure.ref.table)
        return e.name if e else None
    for dep in measure.depends_on:          # derived → follow first resolvable dependency
        dm = by_name.get(dep)
        if dm is not None:
            f = _fact_of(dm, model, by_name, depth + 1)
            if f:
                return f
    return None


def _dependent_counts(model: SemanticModel) -> dict[str, int]:
    counts: dict[str, int] = {}
    for m in model.all_measures():
        for dep in m.depends_on:
            counts[dep] = counts.get(dep, 0) + 1
    return counts


# ── headline / secondary / supporting split ──────────────────────────────────────

def _split_facts(profiles: list[MetricProfile], model: SemanticModel) -> list[FactMetrics]:
    fact_names = {e.name for e in model.entities if e.role == "fact"}
    by_fact: dict[str, list[MetricProfile]] = {}
    for p in profiles:
        if p.fact_entity in fact_names:
            by_fact.setdefault(p.fact_entity, []).append(p)

    out: list[FactMetrics] = []
    for fact, ps in by_fact.items():
        ordered = sorted(ps, key=lambda p: (-p.importance_score, p.tier, p.name))
        names = [p.name for p in ordered]
        out.append(FactMetrics(
            fact_entity=fact,
            headline_measure=names[0] if names else None,
            secondary_measures=names[1:3],
            supporting_measures=names[3:],
        ))
    return out
