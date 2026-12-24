"""
Phase 54B — Narrative Intelligence Adapter tests.

Proves the adapter: exposes only authored knowledge (generates nothing), is immutable and
deterministic, keeps full traceability, is **disabled by default** (byte-identical fallback), and
never perturbs resolution or the Business Context. Additive, unwired — the live narrative path is
untouched.
"""

from __future__ import annotations

import dataclasses

import pytest

import enterprise_knowledge as ek
from enterprise_knowledge.context import (
    BusinessDomainContext, NarrativeIntelligenceAdapter, adapter_enabled, build_business_context,
    disabled_adapter, narrative_adapter_enabled, narrative_adapter_for,
    narrative_adapter_from_context,
)

CRM_COLS = ["customer_churn_rate", "customer_retention_rate", "customer_lifetime_value",
            "net_promoter_score", "sales_win_rate", "lead_conversion", "opportunity", "not_a_column"]
CRM_TABLES = ["crm", "opportunities", "cases"]


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.delenv("EKL_NARRATIVE_ADAPTER", raising=False)
    ek.reset_indexes()
    ek.reload_store()
    yield


def _enabled():
    return narrative_adapter_for(CRM_COLS, tables=CRM_TABLES, org="generic", force_enabled=True)


# ── disabled-by-default = byte-identical fallback ────────────────────────────
def test_disabled_by_default_and_inert():
    assert adapter_enabled() is False
    a = narrative_adapter_for(CRM_COLS, tables=CRM_TABLES, org="generic")  # honours the (off) gate
    assert not a.is_available and a.enabled is False
    assert a.business_domain() is None
    assert a.resolved_kpis() == () and a.executive_reasoning() == ()
    assert a.business_rules() == () and a.relationships() == ()
    assert a.narrative_hints() is None and a.executive_decisions() == ()
    assert a.explainability() is None and a.confidence() == 0.0
    assert a.to_dict() == {"available": False, "enabled": False}


def test_env_gate_enables(monkeypatch):
    monkeypatch.setenv("EKL_NARRATIVE_ADAPTER", "on")
    assert adapter_enabled() is True
    a = narrative_adapter_for(CRM_COLS, tables=CRM_TABLES, org="generic")
    assert a.is_available


def test_disabled_adapter_is_permanently_inert():
    d = disabled_adapter()
    assert not d.is_available and d.to_dict()["available"] is False


# ── exposes the authored context ─────────────────────────────────────────────
def test_exposes_all_requested_context_objects():
    a = _enabled()
    assert a.is_available
    dom = a.business_domain()
    assert isinstance(dom, BusinessDomainContext) and dom.domain == "crm"
    assert dom.knowledge_source.startswith("generic/crm")
    assert a.resolved_kpis() and a.executive_reasoning()
    assert a.business_rules() and a.relationships()
    assert a.narrative_hints() is not None and a.executive_decisions()
    assert a.explainability() is not None
    assert a.confidence() > 0.0


def test_resolved_kpis_filter():
    a = _enabled()
    only = a.resolved_kpis()                          # resolved-in-schema only
    all_ = a.resolved_kpis(only_resolved=False)       # every authored KPI
    assert {k.id for k in only} <= {k.id for k in all_}
    assert len(all_) > len(only)
    assert all(k.resolved_in_schema for k in only)
    assert "customer_churn_rate" in {k.id for k in only}


def test_executive_reasoning_is_lifted_verbatim_not_generated():
    a = _enabled()
    pack = ek.get_store().get("generic", "crm")
    authored = {k["id"]: k for k in pack.kpis}
    for r in a.executive_reasoning():
        src = authored[r.kpi_id]
        # every field equals the authored pack text — the adapter invents nothing
        assert r.business_meaning == src.get("business_meaning", "")
        assert r.executive_decision == src.get("executive_decision", "")
        assert r.narrative_trigger == src.get("narrative_trigger", "")


def test_narrative_hints_are_authored_templates_only():
    a = _enabled()
    pack = ek.get_store().get("generic", "crm")
    authored_templates = pack.narratives.get("templates", {})
    hints = a.narrative_hints()
    assert dict(hints.templates) == authored_templates      # no template injected or altered
    assert hints.subject_singular == pack.narratives.get("subject_singular", "")


# ── traceability ─────────────────────────────────────────────────────────────
def test_every_exposed_element_carries_lineage():
    a = _enabled()
    assert a.business_domain().lineage.get("knowledgePack") == "generic/crm"
    for coll in (a.resolved_kpis(), a.executive_reasoning(), a.business_rules(),
                 a.relationships(), a.executive_decisions()):
        assert coll
        for obj in coll:
            assert obj.lineage.get("knowledgePack") == "generic/crm"
    expl = a.explainability()
    idx = dict(expl.lineage_index)
    assert "kpi:customer_churn_rate" in idx
    assert idx["kpi:customer_churn_rate"].get("knowledgePack") == "generic/crm"


# ── determinism / immutability ───────────────────────────────────────────────
def test_two_adapters_are_byte_identical():
    a, b = _enabled(), _enabled()
    assert a.to_dict() == b.to_dict()
    assert a.fingerprint() == b.fingerprint()
    assert len(a.fingerprint()) == 64


def test_adapter_and_dtos_are_frozen():
    a = _enabled()
    with pytest.raises(dataclasses.FrozenInstanceError):
        a.enabled = False                               # type: ignore[misc]
    dom = a.business_domain()
    with pytest.raises(dataclasses.FrozenInstanceError):
        dom.domain = "x"                                # type: ignore[misc]


# ── no perturbation of resolution / context ──────────────────────────────────
def test_adapter_does_not_change_resolution_output():
    before = ek.resolve_columns(CRM_COLS, tables=CRM_TABLES, org="generic").to_dict()
    _enabled()
    after = ek.resolve_columns(CRM_COLS, tables=CRM_TABLES, org="generic").to_dict()
    assert before == after


def test_from_context_matches_for_helper():
    ctx = build_business_context(CRM_COLS, tables=CRM_TABLES, org="generic")
    a = narrative_adapter_from_context(ctx, enabled=True)
    b = narrative_adapter_for(CRM_COLS, tables=CRM_TABLES, org="generic", force_enabled=True)
    assert a.fingerprint() == b.fingerprint()


def test_low_confidence_schema_yields_unavailable_adapter():
    a = narrative_adapter_for(["zzz1", "zzz2"], tables=["nothing"], org="generic", force_enabled=True)
    assert not a.is_available
    assert a.to_dict()["available"] is False


# ── Narrative Authority consumes adapter interfaces only (Phase 54C) ──────────
def test_narrative_authority_consumes_adapter_interfaces_only():
    # Phase 54C wires Narrative Authority to the adapter, but strictly via read-only, duck-typed
    # interfaces — it must NOT import BusinessContext internals or hard-depend on the EKL package.
    import executive_narrative.narrative_authority as na
    import inspect
    src = inspect.getsource(na)
    assert "context.models" not in src                  # no BusinessContext internals imported
    assert "import enterprise_knowledge" not in src and "from enterprise_knowledge" not in src
    assert hasattr(na, "build_narrative_authority")     # public API intact


# ── narrative_adapter_enabled — Phase A hardening (scoped, not permanent) ────────────────────────
import os  # noqa: E402


class TestNarrativeAdapterEnabledContextManager:
    def test_enables_inside_block(self):
        assert adapter_enabled() is False
        with narrative_adapter_enabled():
            assert adapter_enabled() is True
        assert adapter_enabled() is False

    def test_restores_unset_value_on_normal_exit(self):
        assert "EKL_NARRATIVE_ADAPTER" not in os.environ
        with narrative_adapter_enabled():
            assert os.environ["EKL_NARRATIVE_ADAPTER"] == "true"
        assert "EKL_NARRATIVE_ADAPTER" not in os.environ

    def test_restores_prior_value_on_normal_exit(self, monkeypatch):
        monkeypatch.setenv("EKL_NARRATIVE_ADAPTER", "on")
        with narrative_adapter_enabled():
            assert os.environ["EKL_NARRATIVE_ADAPTER"] == "true"
        assert os.environ["EKL_NARRATIVE_ADAPTER"] == "on"

    def test_exception_safe_restores_on_error(self):
        assert "EKL_NARRATIVE_ADAPTER" not in os.environ
        with pytest.raises(ValueError):
            with narrative_adapter_enabled():
                assert os.environ["EKL_NARRATIVE_ADAPTER"] == "true"
                raise ValueError("boom")
        assert "EKL_NARRATIVE_ADAPTER" not in os.environ

    def test_nested_safe_inner_exit_does_not_clobber_outer(self):
        assert "EKL_NARRATIVE_ADAPTER" not in os.environ
        with narrative_adapter_enabled():
            with narrative_adapter_enabled():
                assert os.environ["EKL_NARRATIVE_ADAPTER"] == "true"
            # inner exited — must still be enabled, because the outer block is still active
            assert os.environ["EKL_NARRATIVE_ADAPTER"] == "true"
        assert "EKL_NARRATIVE_ADAPTER" not in os.environ

    def test_never_leaks_across_unrelated_calls(self):
        """The exact regression this hardening fixes: a caller using the old
        os.environ["EKL_NARRATIVE_ADAPTER"] = "true" pattern permanently changed behavior for every
        later caller sharing the process. This proves that no longer happens."""
        with narrative_adapter_enabled():
            pass
        assert adapter_enabled() is False
        a = narrative_adapter_for(CRM_COLS, tables=CRM_TABLES, org="generic")
        assert not a.is_available
