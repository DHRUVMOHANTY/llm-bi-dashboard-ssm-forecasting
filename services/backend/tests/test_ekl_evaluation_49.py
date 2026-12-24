"""
Phase 49 — Enterprise Knowledge **evaluation framework** tests.

Proves the EKL is now measurable: coverage, quality, benchmarks (legacy vs EKL-enhanced), gap
reporting and the developer dashboard all produce deterministic, explainable numbers — with no AI.
Also verifies Part 5/6: the new shared core modules exist and the retail reference pack inherits
them without duplicating shared concepts.

These are read-only measurements over the shipped knowledge; golden preservation is proven by the
full regression suite continuing to pass.
"""

from __future__ import annotations

import json

import pytest

import enterprise_knowledge as ek
from enterprise_knowledge.evaluation import (
    coverage_for, coverage_for_all, gaps_for, gaps_for_all,
    knowledge_dashboard, quality_for, quality_for_all, render_dashboard,
)
from enterprise_knowledge.evaluation.benchmark import (
    BENCHMARKS, benchmark_summary, run_all_benchmarks, run_benchmark)


@pytest.fixture(autouse=True)
def _fresh_store():
    ek.reset_indexes()
    ek.reload_store()
    yield


def _by_pack(reports):
    return {r.pack: r for r in reports}


# ── Part 5/6: core expansion + retail dedup ──────────────────────────────────
def test_core_modules_added_and_shared():
    core = set(ek.get_store().core_modules())
    assert {"core/products", "core/people", "core/assets"} <= core


def test_retail_dedups_product_into_core():
    retail = ek.get_store().get("generic", "retail")
    assert retail.concepts["product"].source_module == "core/products"
    assert "product" not in retail.own_concept_ids       # no longer duplicated in the BU
    assert "core/products" in retail.inherits and "core/people" in retail.inherits
    # …but retail-specific concepts remain owned
    assert {"footfall", "sell_through", "outlet"} <= retail.own_concept_ids


# ── Part 1: coverage ─────────────────────────────────────────────────────────
def test_coverage_reports_every_pack_with_expected_fields():
    reports = _by_pack(coverage_for_all())
    assert {"generic/retail", "generic/finance", "generic/logistics",
            "generic/manufacturing", "generic/saas"} <= set(reports)
    r = reports["generic/retail"]
    assert 0.0 <= r.overall_coverage <= 1.0
    assert r.total_concepts == r.own_concepts + r.inherited_concepts
    assert r.unknown_concepts == []                      # the reference pack defines all it references


def test_reference_pack_has_highest_coverage():
    reports = _by_pack(coverage_for_all())
    retail = reports["generic/retail"].overall_coverage
    # the fully-authored reference pack out-covers the ontology-only packs. (Phase 52 added the
    # equally-fully-authored generic/hpcl_* packs — peers, not ontology-only — so they are excluded
    # from this "reference beats ontology-only" comparison. Phase 53K/53L/53M added generic/crm,
    # generic/marketing and generic/hr, further fully-authored peers — excluded on the same basis.)
    # Phase 58A: generic/logistics is now a fully-authored production pack, not an ontology-only stub
    # Phase 58B: generic/manufacturing is now a fully-authored production pack, not an ontology-only stub
    # Phase 58C: generic/saas is now a fully-authored production pack, not an ontology-only stub
    _authored_peers = {"generic/crm", "generic/marketing", "generic/hr", "generic/logistics", "generic/manufacturing", "generic/saas"}
    others = [c.overall_coverage for k, c in reports.items()
              if k != "generic/retail" and not k.startswith("generic/hpcl_")
              and k not in _authored_peers]
    assert all(retail > o for o in others)
    assert reports["generic/retail"].kpi_coverage > 0.0
    assert reports["generic/retail"].relationship_coverage > 0.0


# ── Part 2: quality ──────────────────────────────────────────────────────────
def test_quality_scoring_deterministic_and_healthy():
    q = _by_pack(quality_for_all())["generic/retail"]
    assert 0 <= q.overall_quality <= 100
    assert q.validation_errors == 0                      # shipped packs are valid
    assert q.validation_health == pytest.approx(1.0, abs=0.5)
    # Phase 53: embedding availability now reflects the live provider — 1.0 when a real embedding
    # model is installed/active, 0.0 under the Null fallback. Either is honest and deterministic.
    from enterprise_knowledge.embedding import default_provider
    assert q.embedding_availability == (1.0 if default_provider().available else 0.0)
    assert q.inheritance_usage == 1.0                    # retail reuses core concepts


def test_quality_is_deterministic():
    a = [q.to_dict() for q in quality_for_all()]
    b = [q.to_dict() for q in quality_for_all()]
    assert a == b


# ── Part 4: gaps ─────────────────────────────────────────────────────────────
def test_gap_report_flags_missing_kpis_on_ontology_only_packs():
    g = _by_pack(gaps_for_all())["generic/manufacturing"]
    assert g.missing_kpi_definitions                     # manufacturing authored no kpis.json
    assert g.recommendations and isinstance(g.recommendations[0], str)


def test_reference_pack_has_fewest_gaps():
    reports = _by_pack(gaps_for_all())
    retail_gaps = reports["generic/retail"].gap_count
    assert all(retail_gaps <= reports[k].gap_count for k in reports)


def test_gaps_recommend_where_to_author_next():
    g = gaps_for(ek.get_store().get("generic", "saas"))
    # saas has ontology only → should recommend KPI / dimension / narrative authoring
    joined = " ".join(g.recommendations).lower()
    assert "kpi" in joined or "narrative" in joined or "relationship" in joined


# ── Part 3: benchmark (legacy vs EKL) ────────────────────────────────────────
def test_benchmarks_cover_eight_industries():
    assert len(BENCHMARKS) == 8
    names = {b["name"] for b in BENCHMARKS}
    assert {"Retail", "Finance", "Manufacturing", "Logistics",
            "Healthcare", "Insurance", "SaaS", "Energy"} == names


def test_ekl_never_resolves_fewer_than_legacy():
    for r in run_all_benchmarks():
        assert r.ekl_resolved >= r.legacy_resolved, r.name
        assert 0.0 <= r.coverage <= 1.0


def test_ekl_measurably_improves_over_legacy():
    s = benchmark_summary()
    assert s["eklResolved"] > s["legacyResolved"]
    assert s["eklCoverage"] > s["legacyCoverage"]
    assert s["improvement"] >= 5                          # several columns the legacy left OTHER


def test_retail_benchmark_upgrades_domain_and_fills_columns():
    r = run_benchmark(next(b for b in BENCHMARKS if b["name"] == "Retail"))
    assert r.ekl_domain == "retail"
    assert {"footfall", "sell_through"} <= set(r.ekl_filled_columns)
    assert r.detected_kpis                                # surfaced headline KPI concepts


def test_benchmark_is_deterministic():
    assert json.dumps(benchmark_summary(), sort_keys=True) == \
           json.dumps(benchmark_summary(), sort_keys=True)


def test_benchmark_surfaces_uncovered_domains_as_gaps():
    # Healthcare/Insurance have no EKL pack yet → EKL adds nothing beyond legacy (a known gap)
    res = {r.name: r for r in run_all_benchmarks()}
    assert res["Healthcare"].improvement == 0
    assert res["Insurance"].improvement == 0


# ── Part 7: dashboard ────────────────────────────────────────────────────────
def test_dashboard_aggregates_all_units():
    dash = knowledge_dashboard()
    assert dash.business_units == 19           # +retail/terminal (P52) +pipeline (B1) +refinery (C) +lpg (D) +aviation (E) +asset_mgmt (F) +supply_chain (G) +procurement (H) +esg_hse (I) +finance (J) +crm (K) +marketing (L) +hr (M)
    assert dash.concepts > 0 and dash.kpis >= 6
    assert dash.validation_errors == 0
    assert dash.packs_rejected == 0
    assert dash.weakest_unit is not None
    assert dash.recommendations


def test_dashboard_renders_text_report():
    text = render_dashboard()
    assert "ENTERPRISE KNOWLEDGE STATUS" in text
    assert "generic/retail" in text
    assert "RECOMMENDED NEXT" in text


def test_dashboard_is_deterministic():
    assert knowledge_dashboard().to_dict() == knowledge_dashboard().to_dict()
