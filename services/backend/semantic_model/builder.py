"""
Semantic model builder — composes discovery profiles + the relationship graph into
the business-entity :class:`SemanticModel`.

Pure function of its inputs: same source → same model. It promotes physical columns
to named measures/dimensions, types each measure, lifts table joins to entity
relationships, and attaches hierarchies + derived metrics.
"""

from __future__ import annotations

from data_connectors.models import SourceDescriptor
from relationship_engine.models import RelationshipGraph
from schema_discovery import is_identifier_like_name
from schema_discovery.models import (
    NumericSemantic,
    SemanticField,
    SemanticRole,
    SemanticTableProfile,
)

from .calculated_measures import synthesize_calculated_measures
from .count_measures import synthesize_count_measures
from .derived_metrics import suggest_derived_metrics
from .hierarchies import detect_hierarchies
from .models import (
    Dimension,
    Entity,
    EntityRelationship,
    FieldRef,
    Measure,
    MetricType,
    SemanticModel,
    TimeDimension,
)

# Discovery's numeric reading → the model's aggregation guardrail.
_METRIC_TYPE = {
    NumericSemantic.ADDITIVE: MetricType.ADDITIVE,
    NumericSemantic.AVERAGEABLE: MetricType.SEMI_ADDITIVE,
    NumericSemantic.RATIO: MetricType.NON_ADDITIVE,
}


def drop_views(
    source: SourceDescriptor, profiles: list[SemanticTableProfile]
) -> tuple[SourceDescriptor, list[SemanticTableProfile]]:
    """Filter SQL views out of the model inputs.

    Views are denormalized reporting helpers: they duplicate base-table measures and the
    join planner can route through them with no real join condition → cartesian products.
    We model base tables only (the Power BI / LookML default). Returns inputs unchanged if
    the source exposes nothing but views (so a view-only source still produces a model).
    """
    view_tables = {p.table for p in profiles if p.is_view}
    if not view_tables or not any(not p.is_view for p in profiles):
        return source, profiles
    base_profiles = [p for p in profiles if not p.is_view]
    base_source = source.model_copy(update={
        "tables": [t for t in source.tables if t.name not in view_tables],
        "relationship_candidates": [
            rc for rc in source.relationship_candidates
            if rc.from_table not in view_tables and rc.to_table not in view_tables
        ],
    })
    return base_source, base_profiles


def build_semantic_model(
    source: SourceDescriptor,
    profiles: list[SemanticTableProfile],
    graph: RelationshipGraph,
    name: str | None = None,
) -> SemanticModel:
    pk_by_table = {t.name: t.primary_keys for t in source.tables}
    entities: list[Entity] = []
    table_to_entity: dict[str, str] = {}

    for prof in profiles:
        entity = _build_entity(prof, pk_by_table.get(prof.table, []))
        entities.append(entity)
        table_to_entity[prof.table] = entity.name

    # Disambiguate measure/dimension names that collide across entities (e.g. Northwind's
    # "Unit Price" on both Order Details and Products, "City" on Customers and Suppliers).
    # The catalog and query specs key measures/dimensions by NAME, so a collision silently
    # resolves to the wrong table — wrong totals, empty joins. Qualify the duplicates with
    # their entity ("Order Detail Unit Price", "Supplier City"), the standard BI convention.
    _disambiguate_names(entities)

    # Synthesize calculated measures (Revenue = price × qty × (1 − discount), Cost) on the
    # line-item fact, so derived metrics (Profit, Margin %) and ranking have real inputs.
    # Parent/catalog tables (a table referenced as the "one" side of a join, e.g. a Film/Product
    # catalog) must NOT have their per-unit price summed into a fabricated Revenue — pass the
    # referenced-table set so the synthesizer can exclude them.
    parent_tables = {r.to_table for r in graph.relationships}
    synthesize_calculated_measures(entities, parent_tables=parent_tables,
                                   relationships=graph.relationships)

    # Entity-level relationships (skip joins whose endpoints we didn't model).
    relationships = [
        EntityRelationship(
            from_entity=table_to_entity[r.from_table],
            to_entity=table_to_entity[r.to_table],
            from_column=r.from_column, to_column=r.to_column,
            cardinality=r.cardinality, is_active=r.is_active,
        )
        for r in graph.relationships
        if r.from_table in table_to_entity and r.to_table in table_to_entity
    ]

    hierarchies = detect_hierarchies(entities, graph)
    base_measures = [m for e in entities for m in e.measures]
    # Owner-table map so derived ratios never pair operands across unrelated tables (cartesian).
    owner_table = {m.name: e.table for e in entities for m in e.measures}
    derived = suggest_derived_metrics(base_measures, owner_table)

    model = SemanticModel(
        name=name or source.display_name,
        entities=entities,
        relationships=relationships,
        hierarchies=hierarchies,
        derived_metrics=derived,
    )
    # Count measures (Record Count, Order/Customer/Product Count) — synthesized on the
    # assembled model so grain + the declared-FK graph are available (Phase 22 slice 6.5).
    synthesize_count_measures(model, graph)

    # Phase 43: semantic enrichment — infer the business domain + per-column concepts and
    # attach them as plain metadata. Additive and fail-safe: ranking/narrative *read* it
    # when confident, but the model is fully valid with enrichment absent.
    try:
        from semantic_enrichment import enrich_model
        model.enrichment = enrich_model(model).to_dict()
    except Exception:
        model.enrichment = None

    # Phase 44D: domain derived KPIs (ARPU / Average Premium) — needs counts + enrichment, so it
    # runs last. Fail-safe: any error leaves the model exactly as it was.
    try:
        from .derived_metrics import suggest_domain_kpis
        suggest_domain_kpis(model)
    except Exception:
        pass
    return model


def _disambiguate_names(entities: list[Entity]) -> None:
    """Qualify measure/dimension names shared by more than one entity with the entity
    name, in place, so every analytical name resolves to exactly one physical column."""
    from collections import Counter

    m_counts = Counter(m.name for e in entities for m in e.measures)
    d_counts = Counter(d.name for e in entities for d in e.dimensions)
    for e in entities:
        for m in e.measures:
            if m_counts[m.name] > 1:
                m.name = f"{e.name} {m.name}"
        for d in e.dimensions:
            if d_counts[d.name] > 1:
                d.name = f"{e.name} {d.name}"


# ── entity assembly ──────────────────────────────────────────────────────────────

def _build_entity(prof: SemanticTableProfile, primary_key: list[str]) -> Entity:
    # FIX 4 (Phase 41): final fail-safe — even if classification mislabels a key/code/zip/year
    # column as a MEASURE, drop it here so it can never reach a KPI, headline, insight, forecast,
    # or recommendation. The measure pool that leaves this function is identifier-free.
    measures = [
        _measure(prof, f) for f in prof.fields
        if f.role is SemanticRole.MEASURE and not is_identifier_like_name(f.column)
    ]
    dimensions = [
        _dimension(prof, f) for f in prof.fields
        if f.role in (SemanticRole.DIMENSION, SemanticRole.DESCRIPTIVE, SemanticRole.BOOLEAN_FLAG)
    ]
    time_dims = _time_dimensions(prof)
    return Entity(
        name=prof.entity_hint or prof.table,
        table=prof.table,
        schema_name=prof.schema_name,
        role=prof.table_role,
        is_view=prof.is_view,
        grain=_grain_text(prof),
        primary_key=primary_key,
        measures=measures,
        dimensions=dimensions,
        time_dimension=time_dims[0] if time_dims else None,   # primary event date
        time_dimensions=time_dims,                            # all role-playing dates
        row_count=prof.row_count,
    )


def _measure(prof: SemanticTableProfile, f: SemanticField) -> Measure:
    mtype = _METRIC_TYPE.get(f.numeric_semantic or NumericSemantic.ADDITIVE, MetricType.ADDITIVE)
    return Measure(
        name=f.suggested_label or f.column,
        ref=FieldRef(entity=prof.entity_hint or prof.table, table=prof.table, column=f.column),
        aggregation=f.aggregation or "SUM",
        metric_type=mtype,
        format_hint=_format_hint(f),
        description=f.reason,
    )


def _dimension(prof: SemanticTableProfile, f: SemanticField) -> Dimension:
    kind = (
        "geographic" if (f.keyword_match and f.role is SemanticRole.DIMENSION
                         and _is_geo(f)) else
        "descriptive" if f.role is SemanticRole.DESCRIPTIVE else
        "categorical"
    )
    return Dimension(
        name=f.suggested_label or f.column,
        ref=FieldRef(entity=prof.entity_hint or prof.table, table=prof.table, column=f.column),
        kind=kind,
        cardinality=f.cardinality,
        is_high_cardinality=bool(f.is_high_cardinality),
    )


def _time_dimensions(prof: SemanticTableProfile) -> list[TimeDimension]:
    """All date roles on this table (OrderDate, ShippedDate, RequiredDate, …), in column
    order — the first is the primary event date."""
    out: list[TimeDimension] = []
    seen: set[str] = set()
    for f in prof.fields:
        if f.role is not SemanticRole.TIME:
            continue
        td = TimeDimension(
            name=(f.suggested_label or f.column),
            ref=FieldRef(entity=prof.entity_hint or prof.table, table=prof.table, column=f.column),
            grain=f.time_grain or prof.grain_hint,
        )
        if td.name not in seen:
            seen.add(td.name)
            out.append(td)
    return out


# ── small helpers ────────────────────────────────────────────────────────────────

_GEO_TOKENS = ("country", "region", "state", "province", "city", "zip", "postal",
               "location", "territory", "continent", "latitude", "longitude")


def _is_geo(f: SemanticField) -> bool:
    low = f.column.lower()
    return any(tok in low for tok in _GEO_TOKENS)


_VOLUME_UOM_FMT = {"liter", "liters", "litre", "litres", "kl", "gallon", "gallons",
                   "barrel", "barrels", "bbl", "ton", "tons", "tonne", "tonnes"}


def _format_hint(f: SemanticField) -> str:
    if f.numeric_semantic is NumericSemantic.RATIO:
        return "percent"
    low = (f.column + (f.keyword_match or "")).lower()
    # A physical volume/mass (litres, tonnes) is a count, never money — even when the name also
    # carries a money word (e.g. "Sales Liters"). A per-unit price ("Price/Litre") stays currency.
    words = set((f.column.lower() + " " + (f.keyword_match or "").lower())
                .replace("_", " ").replace("-", " ").split())
    if words & _VOLUME_UOM_FMT and "price" not in low and "rate" not in low and "per " not in low:
        return "number"
    if any(k in low for k in ("revenue", "sales", "price", "cost", "amount", "profit",
                              "spend", "budget", "income", "gmv", "arr", "mrr", "ltv")):
        return "currency"
    return "number"


def _grain_text(prof: SemanticTableProfile) -> str:
    if prof.table_role == "fact" and prof.time_field:
        return f"one row per {prof.entity_hint or 'record'} per {prof.grain_hint or 'event'}"
    if prof.table_role == "dimension":
        return f"one row per {prof.entity_hint or 'entity'}"
    return f"one row per {prof.entity_hint or 'record'}"
