"""
Phase 54G — Memo Intelligence Wiring tests.

Memo generation (`schema_assembler.build_executive_memo`) now *can* consume the Phase 54B Narrative
Adapter, but:
  * with no adapter (default) or a disabled adapter, the memo schema is **byte-identical** to before —
    no `businessContext` key is added;
  * with an enabled adapter, only **additive, read-only** business-context traceability is attached —
    no metric, highlight, recommendation, section, ordering or wording changes;
  * Memo generation consumes adapter interfaces only, never mutating the adapter or context.
"""

from __future__ import annotations

import inspect

import pytest

import enterprise_knowledge as ek
from enterprise_knowledge.context import (
    build_business_context, disabled_adapter, narrative_adapter_for, narrative_adapter_from_context,
)
from schema_assembler.memo_builder import build_executive_memo, _business_context_from_adapter

CRM_COLS = ["customer_churn_rate", "customer_retention_rate", "customer_lifetime_value",
            "net_promoter_score", "sales_win_rate", "lead_conversion", "opportunity"]
CRM_TABLES = ["crm", "opportunities", "cases"]


class _FixedDateTime:
    """A frozen clock so two independent memo builds are byte-comparable — the builder stamps a
    wall-clock ``generatedAt`` (``datetime.utcnow().isoformat()``) that otherwise differs per call.
    This is orthogonal to the wiring: the 54G change never touches the timestamp."""
    @classmethod
    def utcnow(cls):
        import datetime as _dt
        return _dt.datetime(2026, 7, 6, 12, 0, 0)


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.delenv("EKL_NARRATIVE_ADAPTER", raising=False)
    monkeypatch.setattr("schema_assembler.memo_builder.datetime", _FixedDateTime)
    ek.reset_indexes()
    ek.reload_store()
    yield


def _enabled_adapter():
    return narrative_adapter_for(CRM_COLS, tables=CRM_TABLES, org="generic", force_enabled=True)


def _memo(panel_df, meta, *, adapter=None):
    return build_executive_memo(panel_df, meta, "ds1234567", verbosity="detailed", adapter=adapter)


# ── byte-identical default / disabled path (real end-to-end memo) ────────────
def test_no_adapter_is_byte_identical_and_has_no_business_context(panel_df, meta):
    m = _memo(panel_df, meta)
    assert "businessContext" not in m


def test_disabled_adapter_is_identical_to_no_adapter(panel_df, meta):
    base = _memo(panel_df, meta)
    dis = _memo(panel_df, meta, adapter=disabled_adapter())
    assert dis == base
    assert "businessContext" not in dis


def test_low_confidence_adapter_adds_nothing(panel_df, meta):
    weak = narrative_adapter_for(["zzz1", "zzz2"], tables=["nothing"], force_enabled=True)
    base = _memo(panel_df, meta)
    out = _memo(panel_df, meta, adapter=weak)
    assert out == base


# ── enabled adapter: additive only, memo content unchanged ───────────────────
def test_enabled_adapter_attaches_only_additive_traceability(panel_df, meta):
    base = _memo(panel_df, meta)
    m = _memo(panel_df, meta, adapter=_enabled_adapter())
    # the memo is unchanged — every pre-existing key is identical
    for key in base:
        assert m[key] == base[key]
    # only one additive key was introduced
    assert set(m) - set(base) == {"businessContext"}
    assert m["businessContext"]["source"] == "narrative_adapter"


def test_memo_content_recommendations_and_ordering_unchanged(panel_df, meta):
    base = _memo(panel_df, meta)
    m = _memo(panel_df, meta, adapter=_enabled_adapter())
    # content, recommendations, metrics ordering, highlights, sections all identical
    assert m["metrics"] == base["metrics"]
    assert m["highlights"] == base["highlights"]
    assert m["recommendations"] == base["recommendations"]
    assert m["summary"] == base["summary"]
    assert m.get("sections") == base.get("sections")


# ── the attached context is adapter-sourced and traceable ────────────────────
def test_business_context_is_adapter_sourced_and_traceable(panel_df, meta):
    m = _memo(panel_df, meta, adapter=_enabled_adapter())
    bc = m["businessContext"]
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
        assert "severity" in r and "message" in r        # business rules


def test_memo_context_matches_adapter_projection():
    adapter = _enabled_adapter()
    bc = _business_context_from_adapter(adapter)
    # the attached context is exactly the adapter's own projection (no re-derivation)
    assert bc["resolvedKpis"] == [k.to_dict() for k in adapter.resolved_kpis()]
    assert bc["businessRules"] == [r.to_dict() for r in adapter.business_rules()]
    assert bc["relationships"] == [r.to_dict() for r in adapter.relationships()]


# ── read-only: no mutation of adapter / context ──────────────────────────────
def test_wiring_does_not_mutate_adapter_or_context(panel_df, meta):
    ctx = build_business_context(CRM_COLS, tables=CRM_TABLES, org="generic")
    adapter = narrative_adapter_from_context(ctx, enabled=True)
    before_ctx = ctx.fingerprint()
    before_adapter = adapter.fingerprint()
    _memo(panel_df, meta, adapter=adapter)
    assert ctx.fingerprint() == before_ctx
    assert adapter.fingerprint() == before_adapter


def test_helper_disabled_and_none_return_none():
    assert _business_context_from_adapter(None) is None
    assert _business_context_from_adapter(disabled_adapter()) is None


# ── adapter-only consumption / API unchanged ─────────────────────────────────
def test_builder_consumes_adapter_interfaces_only():
    # Phase 54G wires Memo generation to the adapter strictly via read-only, duck-typed interfaces —
    # it must NOT import BusinessContext internals or hard-depend on the EKL package.
    import schema_assembler.memo_builder as b
    src = inspect.getsource(b)
    assert "context.models" not in src
    assert "import enterprise_knowledge" not in src and "from enterprise_knowledge" not in src


def test_public_api_has_optional_keyword_adapter():
    sig = inspect.signature(build_executive_memo)
    assert "adapter" in sig.parameters
    assert sig.parameters["adapter"].default is None     # optional; existing callers unaffected
