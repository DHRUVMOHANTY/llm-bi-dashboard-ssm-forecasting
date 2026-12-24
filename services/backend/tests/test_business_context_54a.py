"""
Phase 54A — Business Context Builder tests.

Proves the Business Context Object is: built deterministically, immutable, fully traceable, and
built with **zero mutation** of the knowledge layer or any change to existing resolution. This is an
additive infrastructure phase — the last test class asserts the live resolver output is unchanged.
"""

from __future__ import annotations

import dataclasses

import pytest

import enterprise_knowledge as ek
from enterprise_knowledge.context import (
    BusinessContext, DashboardContextView, DecisionContextView, ExplainabilityContextView,
    MemoContextView, NarrativeContextView, PresentationContextView, StoryPlanContextView,
    build_business_context,
)

# Representative schemas over the three industry-neutral packs + the retail reference.
CRM_COLS = ["customer_churn_rate", "customer_retention_rate", "customer_lifetime_value",
            "net_promoter_score", "sales_win_rate", "lead_conversion", "opportunity", "not_a_column"]
CRM_TABLES = ["crm", "opportunities", "cases"]
HR_COLS = ["headcount", "employee_attrition_rate", "employee_engagement_score", "time_to_hire",
           "vacancy_rate", "org_department", "xyz_unknown"]
HR_TABLES = ["employees", "hr_headcount", "recruitment"]


@pytest.fixture(autouse=True)
def _fresh_store():
    ek.reset_indexes()
    ek.reload_store()
    yield


def _crm():
    return build_business_context(CRM_COLS, tables=CRM_TABLES, org="generic")


# ── construction ─────────────────────────────────────────────────────────────
def test_builds_a_context_for_a_resolved_schema():
    ctx = _crm()
    assert isinstance(ctx, BusinessContext)
    assert ctx.domain.domain == "crm"
    assert ctx.is_confident
    assert ctx.metrics and ctx.dimensions and ctx.kpis
    # a known measure resolved to a metric with units + polarity
    churn = ctx.metric_for("customer_churn_rate")
    assert churn is not None and churn.concept_id == "customer_churn_rate"
    assert churn.polarity == "lower_is_better"
    # the unresolved column is captured, not silently dropped
    assert "not_a_column" in ctx.unresolved_columns
    assert ctx.completeness.n_columns == len(CRM_COLS)
    assert ctx.completeness.n_resolved + ctx.completeness.n_unresolved == len(CRM_COLS)


def test_kpis_are_all_authored_and_flag_resolution():
    ctx = _crm()
    ids = {k.id for k in ctx.kpis}
    assert {"customer_churn_rate", "customer_retention_rate", "sales_win_rate"} <= ids
    resolved = {k.id for k in ctx.kpis if k.resolved_in_schema}
    assert "customer_churn_rate" in resolved            # its concept resolved in the schema
    # a KPI whose concept is absent from the schema is present but flagged unresolved
    assert any(not k.resolved_in_schema for k in ctx.kpis)


def test_relationships_events_rules_decisions_present():
    ctx = _crm()
    assert ctx.relationships and ctx.rules and ctx.events and ctx.decisions
    # relationships flag whether each endpoint resolved in this schema
    assert any(r.from_resolved or r.to_resolved for r in ctx.relationships)
    # decisions are lifted from KPIs and events — never empty strings
    assert all(d.decision for d in ctx.decisions)
    assert any(d.source_kpi for d in ctx.decisions) and any(d.source_event for d in ctx.decisions)


# ── determinism ──────────────────────────────────────────────────────────────
def test_two_independent_builds_are_byte_identical():
    a, b = _crm(), _crm()
    assert a.to_dict() == b.to_dict()
    assert a.fingerprint() == b.fingerprint()


def test_fingerprint_is_stable_and_distinguishes_domains():
    crm = _crm().fingerprint()
    hr = build_business_context(HR_COLS, tables=HR_TABLES, org="generic").fingerprint()
    assert crm != hr                                    # different schemas → different fingerprints
    assert len(crm) == 64                               # sha256 hex


def test_no_clock_or_randomness_in_serialization():
    # a rebuild after a store reload still matches — nothing time/seed dependent
    f1 = _crm().fingerprint()
    ek.reload_store(); ek.reset_indexes()
    f2 = _crm().fingerprint()
    assert f1 == f2


# ── immutability ─────────────────────────────────────────────────────────────
def test_context_is_frozen_and_uses_tuples():
    ctx = _crm()
    assert isinstance(ctx.metrics, tuple) and isinstance(ctx.kpis, tuple)
    with pytest.raises(dataclasses.FrozenInstanceError):
        ctx.metrics = ()                                # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        ctx.metrics[0].column = "x"                     # type: ignore[misc]


# ── traceability ─────────────────────────────────────────────────────────────
def test_every_business_object_carries_lineage():
    ctx = _crm()
    pack_key = f"{ctx.domain.org}/{ctx.domain.business_unit}"
    for coll in (ctx.metrics, ctx.dimensions, ctx.kpis, ctx.relationships, ctx.rules,
                 ctx.events, ctx.decisions, ctx.reasoning):
        assert coll
        for obj in coll:
            assert obj.lineage is not None
            assert obj.lineage.knowledge_pack == pack_key
    assert ctx.completeness.traceability_complete


def test_metric_lineage_traces_to_concept_kpi_rules_relationships():
    ctx = _crm()
    churn = ctx.metric_for("customer_churn_rate")
    lin = churn.lineage
    assert lin.concept_id == "customer_churn_rate"
    assert lin.kpi_id == "customer_churn_rate"
    assert lin.resolution_method in {"alias", "token", "embedding"}
    assert lin.rule_ids and lin.relationship_ids          # authored rules/rels reference the concept
    # reasoning is SHARED by reference (no duplicated metadata)
    assert churn.reasoning is ctx.reasoning_for_kpi("customer_churn_rate")


def test_reused_core_concept_lineage_points_to_core_module():
    # HR reuses core/people.headcount — the metric's lineage must attribute it to core/people
    ctx = build_business_context(HR_COLS, tables=HR_TABLES, org="generic")
    hc = ctx.metric_for("headcount")
    assert hc is not None
    assert hc.lineage.source_module == "core/people"
    # inheritance trace records the same provenance
    core_people = next((e for e in ctx.inheritance_trace if e.module == "core/people"), None)
    assert core_people is not None and "headcount" in core_people.concept_ids


def test_resolution_trace_covers_every_input_column_in_order():
    ctx = _crm()
    assert [s.column for s in ctx.resolution_trace] == CRM_COLS
    unresolved = [s for s in ctx.resolution_trace if not s.resolved]
    assert any(s.column == "not_a_column" for s in unresolved)


# ── no mutation / backward compatibility ─────────────────────────────────────
def test_building_context_does_not_mutate_pack():
    store = ek.get_store()
    pack = store.get("generic", "crm")
    before_concepts = {cid: c.to_dict() for cid, c in pack.concepts.items()}
    before_kpis = [dict(k) for k in pack.kpis]
    before_rels = [dict(r) for r in pack.relationships]
    build_business_context(CRM_COLS, tables=CRM_TABLES, org="generic")
    assert {cid: c.to_dict() for cid, c in pack.concepts.items()} == before_concepts
    assert [dict(k) for k in pack.kpis] == before_kpis
    assert [dict(r) for r in pack.relationships] == before_rels


def test_resolution_output_is_unchanged_by_context_layer():
    # the live resolver output must be identical whether or not the context layer is used
    before = ek.resolve_columns(CRM_COLS, tables=CRM_TABLES, org="generic").to_dict()
    build_business_context(CRM_COLS, tables=CRM_TABLES, org="generic")
    after = ek.resolve_columns(CRM_COLS, tables=CRM_TABLES, org="generic").to_dict()
    assert before == after


def test_unresolvable_schema_yields_empty_generic_context():
    ctx = build_business_context(["zzz_1", "zzz_2"], tables=["nothing"], org="generic")
    assert ctx.domain.domain == "generic"
    assert not ctx.is_confident
    assert ctx.metrics == () and ctx.kpis == ()
    assert ctx.completeness.traceability_complete           # vacuously, still complete
    assert ctx.fingerprint() == build_business_context(["zzz_1", "zzz_2"], tables=["nothing"]).fingerprint()


# ── consumer interfaces (prepared, unwired) ──────────────────────────────────
def test_consumer_views_expose_read_only_slices():
    ctx = _crm()
    assert NarrativeContextView(ctx).narrative_hint is ctx.narrative_hint
    assert StoryPlanContextView(ctx).kpis == ctx.kpis
    assert StoryPlanContextView(ctx).resolved_kpis == tuple(k for k in ctx.kpis if k.resolved_in_schema)
    assert DecisionContextView(ctx).decisions == ctx.decisions
    assert DashboardContextView(ctx).metrics == ctx.metrics
    assert PresentationContextView(ctx).reasoning == ctx.reasoning
    assert MemoContextView(ctx).rules == ctx.rules
    exp = ExplainabilityContextView(ctx)
    assert exp.resolution_trace == ctx.resolution_trace
    idx = exp.lineage_index()
    assert f"metric:customer_churn_rate" in idx
    assert idx["metric:customer_churn_rate"]["knowledgePack"] == "generic/crm"


def test_views_are_frozen():
    ctx = _crm()
    v = DashboardContextView(ctx)
    with pytest.raises(dataclasses.FrozenInstanceError):
        v.context = ctx                                  # type: ignore[misc]
