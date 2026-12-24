"""
Phase 48C — Enterprise Knowledge Layer integration tests.

Proves the EKL is wired into enrich_model ADDITIVELY:

  • EKL disabled → byte-identical to pure legacy enrichment
  • a confident (known-domain) model is byte-identical with EKL on vs off (no second-guessing)
  • a genuine gap (Pipeline Loss, which legacy leaves OTHER) is now filled — with traceability
  • SaaS / manufacturing / logistics business terms are recognised
  • an unknown column stays unresolved (OTHER) — no guessing
  • the enrichment stage overhead stays well under the 10ms budget

Golden-dataset preservation (Chinook/Northwind/AdventureWorks/DVD Rental/Olist) is verified by the
full regression suite continuing to pass; these tests target the EKL-specific behaviour.
"""

from __future__ import annotations

import time

import pytest

from semantic_enrichment import annotate_columns, detect_domain, enrich_model
from semantic_enrichment.knowledge_bridge import consult_knowledge
from semantic_enrichment.models import ConceptRole
from semantic_model.models import (
    Dimension, Entity, FieldRef, Measure, MetricType, SemanticModel, TimeDimension,
)


def _m(name, table, col, fmt="number", mtype=MetricType.ADDITIVE, calc=False):
    return Measure(name=name, ref=FieldRef(entity=table, table=table, column=col),
                   aggregation="SUM", metric_type=mtype, format_hint=fmt, is_calculated=calc)


def _d(name, table, col, kind="categorical", card=None):
    return Dimension(name=name, ref=FieldRef(entity=table, table=table, column=col),
                     kind=kind, cardinality=card)


def _retail_model():
    orders = Entity(
        name="Order", table="orders", role="fact", grain="one per order",
        measures=[_m("Revenue", "orders", "revenue", fmt="currency"),
                  _m("Order Quantity", "orders", "order_quantity"),
                  _m("Profit", "orders", "profit", fmt="currency")],
        dimensions=[_d("Category", "orders", "category", card=8),
                    _d("Region", "customers", "region", kind="geographic")],
        time_dimension=TimeDimension(name="Order Date",
                                     ref=FieldRef(entity="orders", table="orders", column="order_date")),
        row_count=5000)
    customers = Entity(name="Customer", table="customers", role="dimension", grain="one per customer",
                       row_count=300)
    products = Entity(name="Product", table="products", role="dimension", grain="one per product",
                      measures=[_m("Unit Price", "products", "unit_price", fmt="currency")], row_count=120)
    return SemanticModel(name="Retail", entities=[orders, customers, products])


def _pipeline_model():
    ops = Entity(
        name="PipelineOps", table="pipeline_ops", role="fact", grain="one per reading",
        measures=[_m("Pipeline Loss", "pipeline_ops", "pipeline_loss"),       # legacy → OTHER
                  _m("Throughput Volume", "pipeline_ops", "throughput_volume")],
        dimensions=[_d("Terminal", "pipeline_ops", "terminal", card=20)],
        time_dimension=TimeDimension(name="Date",
                                     ref=FieldRef(entity="pipeline_ops", table="pipeline_ops", column="reading_date")),
        row_count=9000)
    return SemanticModel(name="Pipeline", entities=[ops])


def _saas_model():
    subs = Entity(
        name="Subscription", table="subscriptions", role="fact", grain="one per account-month",
        measures=[_m("MonthlyCharges", "subscriptions", "monthly_charges", fmt="currency"),
                  _m("Active Subscriptions", "subscriptions", "active_subscriptions")],
        dimensions=[_d("Plan", "subscriptions", "plan", card=4),
                    _d("Churn", "subscriptions", "churn", card=2)],
        row_count=8000)
    return SemanticModel(name="SaaS", entities=[subs])


def _unknown_model():
    t = Entity(name="Blob", table="blob", role="fact", grain="row",
               measures=[_m("Zorp Metric", "blob", "zorp_metric"),
                         _m("Revenue", "blob", "revenue", fmt="currency")],
               row_count=10)
    return SemanticModel(name="Unknown", entities=[t])


def _ann_by_col(profile):
    return {a.column: a for a in profile.annotations}


# ── 1. disabled == pure legacy ───────────────────────────────────────────────
def test_disabled_equals_pure_legacy(monkeypatch):
    monkeypatch.setenv("EKL_INTEGRATION", "off")
    m = _pipeline_model()
    legacy = detect_domain(m, annotate_columns(m)).to_dict()
    got = enrich_model(m).to_dict()
    assert got == legacy   # EKL off → no change whatsoever


# ── 2. confident known domain identical on vs off ────────────────────────────
def test_confident_domain_identical_on_off(monkeypatch):
    monkeypatch.setenv("EKL_INTEGRATION", "off")
    off = enrich_model(_retail_model()).to_dict()
    monkeypatch.setenv("EKL_INTEGRATION", "on")
    on = enrich_model(_retail_model()).to_dict()
    assert on == off       # nothing was OTHER; legacy was confident → byte-identical


# ── 3. genuine gap filled (Pipeline Loss) with traceability ──────────────────
def test_pipeline_loss_filled_by_ekl(monkeypatch):
    monkeypatch.setenv("EKL_INTEGRATION", "off")
    off = _ann_by_col(enrich_model(_pipeline_model()))
    assert off["pipeline_loss"].concept is ConceptRole.OTHER      # legacy can't classify it

    monkeypatch.setenv("EKL_INTEGRATION", "on")
    on = _ann_by_col(enrich_model(_pipeline_model()))
    pl = on["pipeline_loss"]
    # Phase 53B-1: the purpose-built generic/hpcl_pipeline pack classifies Pipeline Loss as an
    # OUTCOME (unaccounted product — a loss, lower-is-better), which is more precise than the
    # generic-logistics fallback that previously filled it as THROUGHPUT.
    assert pl.concept is ConceptRole.OUTCOME                      # EKL filled it (pipeline pack)
    assert "ekl:" in pl.evidence                                  # traceability (source/alias/conf)
    # a column legacy already understood is untouched
    assert on["throughput_volume"].concept is ConceptRole.THROUGHPUT


# ── 4. business terms recognised ─────────────────────────────────────────────
def test_saas_terms_recognised(monkeypatch):
    monkeypatch.setenv("EKL_INTEGRATION", "on")
    ann = _ann_by_col(enrich_model(_saas_model()))
    assert ann["monthly_charges"].concept is ConceptRole.REVENUE   # recurring revenue


def test_unknown_column_stays_unresolved(monkeypatch):
    monkeypatch.setenv("EKL_INTEGRATION", "on")
    ann = _ann_by_col(enrich_model(_unknown_model()))
    assert ann["zorp_metric"].concept is ConceptRole.OTHER         # no guessing
    assert ann["revenue"].concept is ConceptRole.REVENUE           # legacy still works


# ── 5. fallback: EKL error never breaks enrichment ───────────────────────────
def test_ekl_failure_falls_back(monkeypatch):
    # Force the EKL resolve to raise; enrichment must still return the legacy profile.
    import enterprise_knowledge as ek
    monkeypatch.setattr(ek, "resolve", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    m = _pipeline_model()
    prof = consult_knowledge(m, detect_domain(m, annotate_columns(m)))
    assert prof.domain == "generic"           # unchanged legacy result, no crash


# ── 6. performance: enrichment overhead < 10ms ───────────────────────────────
def test_consult_overhead_under_10ms():
    import enterprise_knowledge as ek
    ek.reload_store(); ek.reset_indexes()
    m = _retail_model()
    base = detect_domain(m, annotate_columns(m))
    consult_knowledge(m, base)  # warm caches (store + indexes)

    n = 50
    t0 = time.perf_counter()
    for _ in range(n):
        consult_knowledge(m, detect_domain(m, annotate_columns(m)))
    mean_ms = (time.perf_counter() - t0) / n * 1000
    assert mean_ms < 10.0, f"EKL consult mean {mean_ms:.2f}ms exceeds 10ms budget"
