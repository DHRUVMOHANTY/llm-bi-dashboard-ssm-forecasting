"""
Phase 54F — Dashboard Intelligence Wiring tests.

Dashboard generation (`query_dashboard.build_query_dashboard`) now *can* consume the Phase 54B
Narrative Adapter, but:
  * with no adapter (default) or a disabled adapter, the dashboard schema is **byte-identical** to
    before — no `businessContext` key is added;
  * with an enabled adapter, only **additive, read-only** business-context traceability is attached —
    no KPI, chart, layout, filter or formatting changes;
  * Dashboard generation consumes adapter interfaces only, never mutating the adapter or context.

The full-schema byte-identical proof is covered by the dashboard regression suites (the default path
adds nothing); here we prove the wiring contract in isolation, without a live semantic runtime.
"""

from __future__ import annotations

import inspect

import pytest

import enterprise_knowledge as ek
from enterprise_knowledge.context import (
    build_business_context, disabled_adapter, narrative_adapter_for, narrative_adapter_from_context,
)
from query_dashboard import build_query_dashboard
from query_dashboard.builder import _business_context_from_adapter

CRM_COLS = ["customer_churn_rate", "customer_retention_rate", "customer_lifetime_value",
            "net_promoter_score", "sales_win_rate", "lead_conversion", "opportunity"]
CRM_TABLES = ["crm", "opportunities", "cases"]


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.delenv("EKL_NARRATIVE_ADAPTER", raising=False)
    ek.reset_indexes()
    ek.reload_store()
    yield


def _enabled_adapter():
    return narrative_adapter_for(CRM_COLS, tables=CRM_TABLES, org="generic", force_enabled=True)


def _attach(adapter) -> dict:
    """Mirror the builder's additive-attach contract exactly: add the key only when non-None."""
    schema: dict = {"dashboardId": "d1", "widgets": [], "sections": []}
    bc = _business_context_from_adapter(adapter)
    if bc is not None:
        schema["businessContext"] = bc
    return schema


# ── byte-identical default / disabled path ───────────────────────────────────
def test_no_adapter_adds_no_business_context():
    assert _business_context_from_adapter(None) is None
    schema = _attach(None)
    assert "businessContext" not in schema


def test_disabled_adapter_is_identical_to_no_adapter():
    assert _business_context_from_adapter(disabled_adapter()) is None
    assert _attach(disabled_adapter()) == _attach(None)


def test_low_confidence_adapter_adds_nothing():
    weak = narrative_adapter_for(["zzz1", "zzz2"], tables=["nothing"], force_enabled=True)
    assert _business_context_from_adapter(weak) is None
    assert _attach(weak) == _attach(None)


# ── enabled adapter: additive only ───────────────────────────────────────────
def test_enabled_adapter_attaches_only_additive_traceability():
    base = _attach(None)
    witha = _attach(_enabled_adapter())
    assert set(witha) - set(base) == {"businessContext"}
    for key in base:
        assert witha[key] == base[key]
    assert witha["businessContext"]["source"] == "narrative_adapter"


def test_business_context_is_adapter_sourced_and_traceable():
    bc = _business_context_from_adapter(_enabled_adapter())
    assert bc["domain"]["domain"] == "crm"
    assert bc["domain"]["lineage"]["knowledgePack"] == "generic/crm"
    assert bc["resolvedKpis"] and bc["businessRules"] and bc["relationships"]
    assert bc["explainability"] is not None and bc["confidence"] > 0.0
    # traceability: KPI + rules + lineage + confidence all preserved
    for k in bc["resolvedKpis"]:
        assert k["lineage"]["knowledgePack"] == "generic/crm"
        assert "id" in k and "name" in k                 # KPI traceability
    for r in bc["businessRules"]:
        assert r["lineage"]["knowledgePack"] == "generic/crm"
        assert "severity" in r and "message" in r        # rule traceability


def test_dashboard_context_matches_adapter_projection():
    adapter = _enabled_adapter()
    bc = _business_context_from_adapter(adapter)
    # the attached context is exactly the adapter's own projection (no re-derivation)
    assert bc["resolvedKpis"] == [k.to_dict() for k in adapter.resolved_kpis()]
    assert bc["businessRules"] == [r.to_dict() for r in adapter.business_rules()]
    assert bc["relationships"] == [r.to_dict() for r in adapter.relationships()]


# ── read-only: no mutation of adapter / context ──────────────────────────────
def test_wiring_does_not_mutate_adapter_or_context():
    ctx = build_business_context(CRM_COLS, tables=CRM_TABLES, org="generic")
    adapter = narrative_adapter_from_context(ctx, enabled=True)
    before_ctx = ctx.fingerprint()
    before_adapter = adapter.fingerprint()
    _business_context_from_adapter(adapter)
    _business_context_from_adapter(adapter)
    assert ctx.fingerprint() == before_ctx
    assert adapter.fingerprint() == before_adapter


def test_projection_is_deterministic():
    a, b = _business_context_from_adapter(_enabled_adapter()), _business_context_from_adapter(_enabled_adapter())
    assert a == b


# ── adapter-only consumption / API unchanged ─────────────────────────────────
def test_builder_consumes_adapter_interfaces_only():
    # Phase 54F wires Dashboard generation to the adapter strictly via read-only, duck-typed
    # interfaces — it must NOT import BusinessContext internals or hard-depend on the EKL package.
    import query_dashboard.builder as b
    src = inspect.getsource(b)
    assert "context.models" not in src
    assert "import enterprise_knowledge" not in src and "from enterprise_knowledge" not in src


def test_public_api_has_optional_keyword_adapter():
    sig = inspect.signature(build_query_dashboard)
    assert "adapter" in sig.parameters
    p = sig.parameters["adapter"]
    assert p.default is None                             # optional; existing callers unaffected
