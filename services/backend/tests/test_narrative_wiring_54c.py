"""
Phase 54C — Narrative Intelligence Wiring tests.

Narrative Authority now *can* consume the Phase 54B Narrative Adapter, but:
  * with no adapter (default) or a disabled adapter, the narrative is **byte-identical** to before;
  * with an enabled adapter, only **additive, read-only** business-context traceability is attached —
    the archetype / headline / decision / confidence / wording are unchanged;
  * Narrative Authority consumes adapter interfaces only, never mutating the adapter or context.
"""

from __future__ import annotations

import pytest

import enterprise_knowledge as ek
from enterprise_knowledge.context import (
    build_business_context, disabled_adapter, narrative_adapter_for, narrative_adapter_from_context,
)
from executive_narrative import apply_narrative_authority, build_narrative_authority
from entity_intelligence.models import (
    AttributionResult, EntityOpportunity, EntityRootCause, GrowthStasisFinding, MemberChange,
    RootCauseChain,
)

CRM_COLS = ["customer_churn_rate", "customer_retention_rate", "customer_lifetime_value",
            "net_promoter_score", "sales_win_rate", "lead_conversion", "opportunity"]
CRM_TABLES = ["crm", "opportunities", "cases"]


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.delenv("EKL_NARRATIVE_ADAPTER", raising=False)
    ek.reset_indexes()
    ek.reload_store()
    yield


def _rc():
    return EntityRootCause(
        metric="Revenue",
        stasis=GrowthStasisFinding(5, 466.0, 0.03, 0.2, True,
                                   "Revenue flat for 5 periods; no durable growth engine.", 0.72),
        chain=RootCauseChain("flat", [], "plateau", 0.72, True),
        attributions=[AttributionResult("Revenue", "Country", 478, 451, -27, 324, "below_noise",
                                         0.2, [MemberChange("USA", 128, 85, -43, -33.5, 0.13, 1.59,
                                                            "deteriorating")], "noise")],
        opportunities=[EntityOpportunity("fastest_growing", "United Kingdom", "Country",
                                         "UK grew +190% on a material base.", 0.6)])


def _enabled_adapter():
    return narrative_adapter_for(CRM_COLS, tables=CRM_TABLES, org="generic", force_enabled=True)


# ── byte-identical default / disabled path ───────────────────────────────────
def test_no_adapter_is_byte_identical_and_has_no_business_context():
    auth = build_narrative_authority(_rc(), legacy_hint="turnaround")
    d = auth.to_dict()
    assert auth.business_context is None
    assert "businessContext" not in d
    assert set(d) == {"archetype", "legacyArchetype", "headline", "executivePosition",
                      "rootCauseSummary", "decision", "confidence", "rationale"}


def test_disabled_adapter_is_identical_to_no_adapter():
    base = build_narrative_authority(_rc(), legacy_hint="turnaround").to_dict()
    dis = build_narrative_authority(_rc(), legacy_hint="turnaround",
                                    adapter=disabled_adapter()).to_dict()
    assert dis == base
    assert "businessContext" not in dis


def test_governance_stamping_unchanged_when_disabled():
    auth = build_narrative_authority(_rc(), legacy_hint="turnaround")
    by_kind = {"dashboard": {"executiveSummary": {"summary": ""}},
               "memo": {"title": "A Mixed Picture", "summary": ""}}
    apply_narrative_authority(by_kind, auth)
    for s in by_kind.values():
        assert "businessContext" not in s["narrativeAuthority"]


# ── enabled adapter: additive only, verdict unchanged ────────────────────────
def test_enabled_adapter_attaches_only_additive_traceability():
    # _rc()'s primary metric is "Revenue", which the CRM pack does not author as a KPI, so Phase-55A
    # wording enrichment does NOT fire here — only the 54C additive traceability key is introduced.
    base = build_narrative_authority(_rc(), legacy_hint="turnaround").to_dict()
    auth = build_narrative_authority(_rc(), legacy_hint="turnaround", adapter=_enabled_adapter())
    d = auth.to_dict()
    # the verdict is unchanged — every pre-existing field is identical, EXCEPT decision.optionA:
    # v1.2 Task 2/7 made it intentionally domain-aware (resolved from this same adapter) on a
    # strategic_stagnation verdict — every other decision field (chosen/optionB/reason/
    # supporting) is still byte-identical, which is the real invariant this test protects.
    for key in base:
        if key == "decision":
            dd, bd = dict(d[key]), dict(base[key])
            dd.pop("optionA", None)
            bd.pop("optionA", None)
            assert dd == bd
            continue
        assert d[key] == base[key]
    # only one additive key was introduced
    assert set(d) - set(base) == {"businessContext"}
    assert d["businessContext"]["source"] == "narrative_adapter"


def test_business_context_is_adapter_sourced_and_traceable():
    auth = build_narrative_authority(_rc(), adapter=_enabled_adapter())
    bc = auth.business_context
    assert bc["domain"]["domain"] == "crm"
    assert bc["domain"]["lineage"]["knowledgePack"] == "generic/crm"
    assert bc["resolvedKpis"] and bc["executiveReasoning"] and bc["businessRules"]
    assert bc["relationships"] and bc["executiveDecisions"]
    assert bc["explainability"] is not None and bc["confidence"] > 0.0
    # traceability: pack + reasoning + rule + confidence + lineage all preserved
    for r in bc["executiveReasoning"]:
        assert r["lineage"]["knowledgePack"] == "generic/crm"
        assert "businessMeaning" in r and "executiveDecision" in r
    for r in bc["businessRules"]:
        assert r["lineage"]["knowledgePack"] == "generic/crm"


def test_narrative_authority_matches_adapter_projection():
    adapter = _enabled_adapter()
    auth = build_narrative_authority(_rc(), adapter=adapter)
    a = auth.business_context
    # the attached context is exactly the adapter's own projection (no re-derivation)
    assert a["resolvedKpis"] == [k.to_dict() for k in adapter.resolved_kpis()]
    assert a["businessRules"] == [r.to_dict() for r in adapter.business_rules()]
    assert a["narrativeHints"] == (adapter.narrative_hints().to_dict()
                                   if adapter.narrative_hints() else None)


# ── read-only: no mutation of adapter / context ──────────────────────────────
def test_wiring_does_not_mutate_adapter_or_context():
    ctx = build_business_context(CRM_COLS, tables=CRM_TABLES, org="generic")
    adapter = narrative_adapter_from_context(ctx, enabled=True)
    before_ctx = ctx.fingerprint()
    before_adapter = adapter.fingerprint()
    build_narrative_authority(_rc(), adapter=adapter)
    assert ctx.fingerprint() == before_ctx
    assert adapter.fingerprint() == before_adapter


def test_low_confidence_adapter_adds_nothing():
    # an adapter over an unresolvable schema is unavailable → no business context, identical output
    weak = narrative_adapter_for(["zzz1", "zzz2"], tables=["nothing"], force_enabled=True)
    base = build_narrative_authority(_rc()).to_dict()
    out = build_narrative_authority(_rc(), adapter=weak).to_dict()
    assert out == base


# ── API unchanged ─────────────────────────────────────────────────────────────
def test_public_api_signature_unchanged_for_existing_callers():
    # existing positional/keyword call still works (adapter is optional, keyword-only)
    auth = build_narrative_authority(_rc(), legacy_hint="risk_alert", decision=None)
    assert auth.archetype and auth.headline
    assert auth.business_context is None
