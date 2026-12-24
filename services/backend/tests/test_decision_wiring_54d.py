"""
Phase 54D — Decision Intelligence Wiring tests.

Decision Intelligence now *can* consume the Phase 54B Narrative Adapter, but:
  * with no adapter (default) or a disabled adapter, the DecisionPackage is **byte-identical** to
    before (both the sufficient and the insufficient path);
  * with an enabled adapter, only **additive, read-only** business-context traceability is attached —
    the recommended action / alternative / ranking / scoring / confidence / evidence are unchanged;
  * Decision Intelligence consumes adapter interfaces only, never mutating the adapter or context,
    and generates no new recommendation and changes no ranking.
"""

from __future__ import annotations

import pytest

import enterprise_knowledge as ek
from enterprise_knowledge.context import (
    build_business_context, disabled_adapter, narrative_adapter_for, narrative_adapter_from_context,
)
from decision_intelligence import (
    build_decision_package, inject_dashboard, inject_memo, inject_presentation,
)
from executive_narrative import build_narrative_authority
from entity_intelligence.models import (
    AttributionResult, EntityOpportunity, EntityRootCause, GrowthStasisFinding, MemberChange,
    RootCauseChain,
)

CRM_COLS = ["customer_churn_rate", "customer_retention_rate", "customer_lifetime_value",
            "net_promoter_score", "sales_win_rate", "lead_conversion", "opportunity"]
CRM_TABLES = ["crm", "opportunities", "cases"]

_PACKAGE_KEYS = {"metric", "sufficient", "recommendedAction", "alternativeAction", "costOfInaction",
                 "decisionConfidence", "decisionScore", "expectedOutcome", "supportingEvidence",
                 "recommendedOption", "alternativeOption", "opportunities", "archetype", "headline",
                 "insufficientReason"}

# v2.0 Task 13: ``decisionConfidence``/``decisionScore`` are now INTENTIONALLY adapter-sensitive —
# ``traceability`` (a new confidence factor) legitimately differs based on whether the adapter can
# resolve this metric to an authored EKL KPI, and ``decisionScore``/``recommendedOption.score``/
# ``recommendedOption.confidence`` (and the same on ``alternativeOption``) all derive from it. The
# DECISION itself (recommendedAction/alternativeAction/ranking/evidence/archetype/headline/title/
# rationale/urgency) is the real invariant these tests protect and must still be byte-identical.
_CONFIDENCE_SENSITIVE_KEYS = {"decisionConfidence", "decisionScore"}
_CONFIDENCE_SENSITIVE_SUBKEYS = {"confidence", "score"}   # inside recommendedOption/alternativeOption


def _strip_confidence(value):
    """Recursively drop any dict key in ``_CONFIDENCE_SENSITIVE_SUBKEYS`` so the remaining
    structure only contains fields confidence/score-sensitivity never touches."""
    if isinstance(value, dict):
        return {k: _strip_confidence(v) for k, v in value.items()
                if k not in _CONFIDENCE_SENSITIVE_SUBKEYS}
    if isinstance(value, list):
        return [_strip_confidence(v) for v in value]
    return value


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.delenv("EKL_NARRATIVE_ADAPTER", raising=False)
    ek.reset_indexes()
    ek.reload_store()
    yield


def _rc():
    """A stasis rc → the sufficiency gate passes, so the full (sufficient) package is built."""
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


def _rc_insufficient():
    """No stasis, no chain causes, no risk, no opportunity → the honest 'insufficient' package."""
    return EntityRootCause(metric="Revenue", stasis=None, chain=None,
                           attributions=[], opportunities=[])


def _authority(rc):
    return build_narrative_authority(rc)


def _enabled_adapter():
    return narrative_adapter_for(CRM_COLS, tables=CRM_TABLES, org="generic", force_enabled=True)


def _pkg(rc, *, adapter=None):
    return build_decision_package(rc=rc, authority=_authority(rc), adapter=adapter)


# ── byte-identical default / disabled path ───────────────────────────────────
def test_no_adapter_is_byte_identical_and_has_no_business_context():
    pkg = _pkg(_rc())
    d = pkg.to_dict()
    assert pkg.business_context is None
    assert "businessContext" not in d
    assert set(d) == _PACKAGE_KEYS


def test_disabled_adapter_is_identical_to_no_adapter():
    base = _pkg(_rc()).to_dict()
    dis = _pkg(_rc(), adapter=disabled_adapter()).to_dict()
    assert dis == base
    assert "businessContext" not in dis


def test_insufficient_path_is_byte_identical_without_adapter():
    pkg = _pkg(_rc_insufficient())
    d = pkg.to_dict()
    assert d["sufficient"] is False
    assert pkg.business_context is None
    assert "businessContext" not in d
    assert set(d) == _PACKAGE_KEYS


# ── enabled adapter: additive only, decision unchanged ───────────────────────
def test_enabled_adapter_attaches_only_additive_traceability():
    base = _pkg(_rc()).to_dict()
    d = _pkg(_rc(), adapter=_enabled_adapter()).to_dict()
    # the decision is unchanged — every pre-existing field is identical, except confidence/score
    # (v2.0 Task 13 — see _CONFIDENCE_SENSITIVE_KEYS/_CONFIDENCE_SENSITIVE_SUBKEYS)
    for key in base:
        if key in _CONFIDENCE_SENSITIVE_KEYS:
            continue
        assert _strip_confidence(d[key]) == _strip_confidence(base[key])
    # only one additive key was introduced
    assert set(d) - set(base) == {"businessContext"}
    assert d["businessContext"]["source"] == "narrative_adapter"


def test_insufficient_path_also_carries_context_additively():
    base = _pkg(_rc_insufficient()).to_dict()
    d = _pkg(_rc_insufficient(), adapter=_enabled_adapter()).to_dict()
    for key in base:
        if key in _CONFIDENCE_SENSITIVE_KEYS:
            continue
        assert _strip_confidence(d[key]) == _strip_confidence(base[key])
    assert set(d) - set(base) == {"businessContext"}
    assert d["sufficient"] is False                     # the honest verdict is preserved


def test_recommendation_and_ranking_unchanged_with_adapter():
    base = _pkg(_rc())
    witha = _pkg(_rc(), adapter=_enabled_adapter())
    # no new recommendation, no re-ranking — confidence/score MAY differ (v2.0 Task 13: traceability
    # is now a real, adapter-sensitive confidence factor)
    assert witha.recommended_action == base.recommended_action
    assert witha.alternative_action == base.alternative_action
    assert [o.to_dict() for o in witha.opportunities] == [o.to_dict() for o in base.opportunities]
    assert witha.supporting_evidence == base.supporting_evidence


def test_business_context_is_adapter_sourced_and_traceable():
    pkg = _pkg(_rc(), adapter=_enabled_adapter())
    bc = pkg.business_context
    assert bc["domain"]["domain"] == "crm"
    assert bc["domain"]["lineage"]["knowledgePack"] == "generic/crm"
    assert bc["executiveDecisions"] and bc["executiveReasoning"] and bc["businessRules"]
    assert bc["resolvedKpis"]
    assert bc["explainability"] is not None and bc["confidence"] > 0.0
    # traceability: pack + reasoning + rule + confidence + lineage all preserved
    for r in bc["executiveReasoning"]:
        assert r["lineage"]["knowledgePack"] == "generic/crm"
    for r in bc["businessRules"]:
        assert r["lineage"]["knowledgePack"] == "generic/crm"


def test_decision_context_matches_adapter_projection():
    adapter = _enabled_adapter()
    pkg = build_decision_package(rc=_rc(), authority=_authority(_rc()), adapter=adapter)
    bc = pkg.business_context
    # the attached context is exactly the adapter's own projection (no re-derivation)
    assert bc["executiveDecisions"] == [d.to_dict() for d in adapter.executive_decisions()]
    assert bc["businessRules"] == [r.to_dict() for r in adapter.business_rules()]
    assert bc["resolvedKpis"] == [k.to_dict() for k in adapter.resolved_kpis()]


# ── read-only: no mutation of adapter / context ──────────────────────────────
def test_wiring_does_not_mutate_adapter_or_context():
    ctx = build_business_context(CRM_COLS, tables=CRM_TABLES, org="generic")
    adapter = narrative_adapter_from_context(ctx, enabled=True)
    before_ctx = ctx.fingerprint()
    before_adapter = adapter.fingerprint()
    build_decision_package(rc=_rc(), authority=_authority(_rc()), adapter=adapter)
    assert ctx.fingerprint() == before_ctx
    assert adapter.fingerprint() == before_adapter


def test_low_confidence_adapter_adds_nothing():
    weak = narrative_adapter_for(["zzz1", "zzz2"], tables=["nothing"], force_enabled=True)
    base = _pkg(_rc()).to_dict()
    out = _pkg(_rc(), adapter=weak).to_dict()
    assert out == base


# ── surfaces byte-identical when disabled (no Dashboard/Memo/Presentation change) ──
def test_surfaces_are_byte_identical_when_disabled():
    pkg_base = _pkg(_rc())
    pkg_dis = _pkg(_rc(), adapter=disabled_adapter())
    for inject in (inject_dashboard, inject_memo, inject_presentation):
        a: dict = {"slides": [{"type": "summary", "title": "Key Takeaways"}],
                   "sections": [{"title": "Decision", "paragraphs": []}]}
        b: dict = {"slides": [{"type": "summary", "title": "Key Takeaways"}],
                   "sections": [{"title": "Decision", "paragraphs": []}]}
        inject(a, pkg_base)
        inject(b, pkg_dis)
        assert a == b
        assert "businessContext" not in a.get("decisionIntelligence", {})


# ── adapter-only consumption / API unchanged ─────────────────────────────────
def test_decision_engine_consumes_adapter_interfaces_only():
    # Phase 54D wires Decision Intelligence to the adapter strictly via read-only, duck-typed
    # interfaces — it must NOT import BusinessContext internals or hard-depend on the EKL package.
    import decision_intelligence.decision_engine as de
    import inspect
    src = inspect.getsource(de)
    assert "context.models" not in src
    assert "import enterprise_knowledge" not in src and "from enterprise_knowledge" not in src


def test_public_api_signature_unchanged_for_existing_callers():
    # existing keyword call still works (adapter is optional, keyword-only)
    pkg = build_decision_package(rc=_rc(), authority=_authority(_rc()))
    assert pkg.recommended_action
    assert pkg.business_context is None
