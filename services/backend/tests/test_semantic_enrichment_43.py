"""
Phase 43 — semantic enrichment tests.

Domain detection, column-role annotation, the domain KPI boost, and narrative grounding
are pure functions of the semantic model, so they're tested with small hand-built models
(no DB) plus a couple of live-fixture assertions for end-to-end wiring.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from semantic_enrichment import (
    annotate_columns, detect_domain, domain_kpi_boost, enrich_model, ground_narrative,
)
from semantic_enrichment.models import ConceptRole
from semantic_model.models import (
    Dimension, Entity, FieldRef, Measure, MetricType, SemanticModel, TimeDimension,
)


def _measure(name, table, col, fmt="number", mtype=MetricType.ADDITIVE, calc=False):
    return Measure(name=name, ref=FieldRef(entity=table, table=table, column=col),
                   aggregation="SUM", metric_type=mtype, format_hint=fmt, is_calculated=calc)


def _dim(name, table, col, kind="categorical", card=None):
    return Dimension(name=name, ref=FieldRef(entity=table, table=table, column=col),
                     kind=kind, cardinality=card)


def _sports_model():
    results = Entity(
        name="Result", table="results", role="fact", grain="one row per result",
        measures=[_measure("Points", "results", "points"),
                  _measure("Pit Duration", "results", "pit_duration")],
        dimensions=[_dim("Position", "results", "positionText", card=25)],
        time_dimension=TimeDimension(name="Date", ref=FieldRef(entity="races", table="races", column="date")),
        row_count=26000)
    drivers = Entity(name="Driver", table="drivers", role="dimension", grain="one per driver",
                     dimensions=[_dim("Driver Name", "drivers", "surname", kind="descriptive")],
                     row_count=860)
    constructors = Entity(name="Constructor", table="constructors", role="dimension",
                          grain="one per constructor", row_count=210)
    circuits = Entity(name="Circuit", table="circuits", role="dimension", grain="one per circuit",
                      dimensions=[_dim("Country", "circuits", "country", kind="geographic")],
                      row_count=77)
    return SemanticModel(name="F1", entities=[results, drivers, constructors, circuits])


def _shop_model():
    orders = Entity(
        name="Order", table="orders", role="fact", grain="one per order",
        measures=[_measure("Revenue", "orders", "revenue", fmt="currency"),
                  _measure("Cost", "orders", "cost", fmt="currency")],
        dimensions=[_dim("Status", "orders", "status", card=5)],
        time_dimension=TimeDimension(name="Order Date", ref=FieldRef(entity="orders", table="orders", column="order_date")),
        row_count=5000)
    customers = Entity(name="Customer", table="customers", role="dimension", grain="one per customer",
                       dimensions=[_dim("Region", "customers", "region", kind="geographic")],
                       row_count=300)
    products = Entity(name="Product", table="products", role="dimension", grain="one per product",
                      measures=[_measure("Unit Price", "products", "price")], row_count=120)
    return SemanticModel(name="Shop", entities=[orders, customers, products])


# ── 43B column annotation ───────────────────────────────────────────────────────────

def test_annotation_assigns_concepts():
    ann = {a.column: a.concept for a in annotate_columns(_shop_model())}
    assert ann["revenue"] is ConceptRole.REVENUE
    assert ann["cost"] is ConceptRole.COST
    assert ann["region"] is ConceptRole.LOCATION
    assert ann["status"] is ConceptRole.STATUS
    assert ann["order_date"] is ConceptRole.TIMESTAMP


def test_performance_concept_detected():
    ann = {a.column: a.concept for a in annotate_columns(_sports_model())}
    assert ann["points"] is ConceptRole.PERFORMANCE


# ── 43A domain detection ────────────────────────────────────────────────────────────

def test_detects_sports_domain():
    m = _sports_model()
    prof = detect_domain(m, annotate_columns(m))
    assert prof.domain == "sports"
    assert prof.is_confident
    assert "championship" in prof.metric_noun
    assert {"drivers", "constructors", "races"} & set(prof.actor_terms)


def test_detects_retail_or_ecommerce_for_shop():
    m = _shop_model()
    prof = detect_domain(m, annotate_columns(m))
    assert prof.domain in ("retail", "ecommerce", "marketplace")
    assert prof.is_confident


def test_unknown_schema_falls_back_to_generic():
    e = Entity(name="Blob", table="blob", role="fact", grain="row",
               measures=[_measure("Widget Volume", "blob", "wv"),
                         _measure("Gizmo Index", "blob", "gi")], row_count=100)
    m = SemanticModel(name="Mystery", entities=[e])
    prof = detect_domain(m, annotate_columns(m))
    assert prof.domain == "generic"
    assert not prof.is_confident


# ── 43C KPI boost ───────────────────────────────────────────────────────────────────

def test_domain_boost_prefers_lead_kpi():
    m = _sports_model()
    enr = enrich_model(m).to_dict()
    # Points (performance) is the sports lead KPI → positive boost; Pit Duration (tenure) → none.
    assert domain_kpi_boost(enr, "Points") > 0
    assert domain_kpi_boost(enr, "Pit Duration") == 0.0


def test_domain_revenue_label_relabels_generic_total():
    from semantic_enrichment.kpi_library import domain_revenue_label
    market = {"isConfident": True, "domain": "marketplace",
              "measureConcepts": {"Revenue": "revenue", "Average Value per Unit": "revenue"}}
    assert domain_revenue_label(market, "Revenue", "currency") == "GMV"
    # an average is never relabelled to GMV even though its concept is revenue
    assert domain_revenue_label(market, "Average Value per Unit", "currency") is None
    rentals = {"isConfident": True, "domain": "rentals", "measureConcepts": {"Amount": "revenue"}}
    assert domain_revenue_label(rentals, "Amount", "currency") == "Rental Revenue"
    # retail has no precise revenue term → keep the measure's own name
    retail = {"isConfident": True, "domain": "retail", "measureConcepts": {"Revenue": "revenue"}}
    assert domain_revenue_label(retail, "Revenue", "currency") is None


def test_generic_domain_gives_no_boost():
    e = Entity(name="Blob", table="blob", role="fact", grain="row",
               measures=[_measure("Widget Volume", "blob", "wv")], row_count=100)
    enr = enrich_model(SemanticModel(name="M", entities=[e])).to_dict()
    assert domain_kpi_boost(enr, "Widget Volume") == 0.0


# ── 43E narrative grounding ─────────────────────────────────────────────────────────

def test_grounding_rephrases_in_domain_language():
    m = _sports_model()
    enr = enrich_model(m).to_dict()
    auth = SimpleNamespace(archetype="strategic_stagnation",
                           headline="The Business Is Standing Still",
                           executive_position="Revenue has been flat.")
    rep = ground_narrative(auth, enr)
    assert rep["grounded"]
    assert auth.headline != "The Business Is Standing Still"
    # must speak the sport's language (criterion: drivers/constructors/races/championship)
    spoken = (auth.headline + " " + auth.executive_position).lower()
    assert any(w in spoken for w in ("championship", "drivers", "constructors", "races"))


def test_grounding_noop_for_generic_domain():
    auth = SimpleNamespace(archetype="strategic_stagnation",
                           headline="The Business Is Standing Still",
                           executive_position="Flat.")
    rep = ground_narrative(auth, {"isConfident": False})
    assert not rep["grounded"]
    assert auth.headline == "The Business Is Standing Still"


def test_grounding_preserves_verdict_direction():
    """Grounding may change vocabulary but never the archetype/direction."""
    m = _shop_model()
    enr = enrich_model(m).to_dict()
    auth = SimpleNamespace(archetype="controlled_decline",
                           headline="Gradual Erosion", executive_position="Down.")
    ground_narrative(auth, enr)
    assert "Erod" in auth.headline  # decline stays a decline


def test_grounding_prefers_real_metric_over_generic_domain_noun():
    """Executive Quality Sprint 1, Work Item 1/3 — the archetype template must name the ACTUAL
    headline KPI the ranking selected, not the domain's static vocabulary noun. Before this fix,
    every strategic_stagnation dashboard in a confidently-detected domain got the exact same
    phrase (e.g. "Sales Has Plateaued") regardless of which metric was really driving the story —
    Phase 71's own top finding (F020, 51/76 dashboards)."""
    m = _shop_model()
    enr = enrich_model(m).to_dict()
    auth = SimpleNamespace(archetype="strategic_stagnation",
                           headline="The Business Is Standing Still",
                           executive_position="Flat.")
    rep = ground_narrative(auth, enr, metric="Attrition Rate")
    assert rep["grounded"]
    assert auth.headline == "Attrition Rate Has Plateaued"


def test_grounding_falls_back_to_domain_noun_without_a_metric():
    """Unchanged legacy behavior when no concrete metric is supplied (metric=None)."""
    m = _sports_model()
    enr = enrich_model(m).to_dict()
    auth = SimpleNamespace(archetype="strategic_stagnation",
                           headline="The Business Is Standing Still",
                           executive_position="Revenue has been flat.")
    rep = ground_narrative(auth, enr)
    assert rep["grounded"]
    spoken = (auth.headline + " " + auth.executive_position).lower()
    assert any(w in spoken for w in ("championship", "drivers", "constructors", "races"))
