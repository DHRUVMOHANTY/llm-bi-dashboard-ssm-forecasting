"""
Phase 55C — Decision Enrichment tests.

55C adds authored business rationale to the DecisionPackage (not the NarrativeAuthority):
  * ``pkg.decision_enrichment`` — additive, fully-traced authored-context block (new field).
  * ``pkg.recommended_option.rationale`` — one authored definitional clause appended (only for
    ``sufficient=True`` packages; idempotent).

All 54D and 55A/55B guarantees are preserved:
  * No adapter / disabled adapter → byte-identical to pre-55C.
  * Unauthored metric (e.g. "Revenue" in CRM) → no-op.
  * Insufficient packages gain ``decision_enrichment`` block but NOT rationale change.
  * Recommended action, alternative, scores, confidence, evidence ordering unchanged.
  * Zero unsupported statements.
  * Deterministic.
"""

from __future__ import annotations

import pytest

import enterprise_knowledge as ek
from enterprise_knowledge.context import disabled_adapter, narrative_adapter_for
from decision_intelligence import build_decision_package
from executive_narrative import build_narrative_authority
from entity_intelligence.models import (
    AttributionResult, EntityOpportunity, EntityRootCause, GrowthStasisFinding, MemberChange,
    RootCauseChain,
)
from narrative_enrichment import enrich_decision_package, unsupported_statement_count
from narrative_enrichment.enrich import _authored_corpus

CRM_COLS = ["customer_churn_rate", "customer_retention_rate", "customer_lifetime_value",
            "net_promoter_score", "sales_win_rate", "lead_conversion", "opportunity",
            "customer_satisfaction", "complaint_rate", "first_contact_resolution"]
CRM_TABLES = ["crm", "opportunities", "cases"]


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.delenv("EKL_NARRATIVE_ADAPTER", raising=False)
    ek.reset_indexes()
    ek.reload_store()
    yield


def _rc(metric="customer_retention_rate"):
    return EntityRootCause(
        metric=metric,
        stasis=GrowthStasisFinding(5, 466.0, 0.03, 0.2, True,
                                   f"{metric} flat for 5 periods; no durable growth engine.", 0.72),
        chain=RootCauseChain("flat", [], "plateau", 0.72, True),
        attributions=[AttributionResult(metric, "Country", 478, 451, -27, 324, "below_noise",
                                        0.2, [MemberChange("USA", 128, 85, -43, -33.5, 0.13, 1.59,
                                                           "deteriorating")], "noise")],
        opportunities=[EntityOpportunity("fastest_growing", "United Kingdom", "Country",
                                         "UK grew +190% on a material base.", 0.6)])


def _rc_insufficient(metric="customer_retention_rate"):
    return EntityRootCause(metric=metric, stasis=None, chain=None, attributions=[], opportunities=[])


def _enabled_adapter():
    return narrative_adapter_for(CRM_COLS, tables=CRM_TABLES, org="generic", force_enabled=True)


def _pkg(rc, *, adapter=None):
    return build_decision_package(rc=rc, authority=build_narrative_authority(rc), adapter=adapter)


# ── byte-identical when no adapter / disabled ─────────────────────────────────
def test_no_adapter_no_decision_enrichment():
    pkg = _pkg(_rc())
    assert pkg.decision_enrichment is None
    assert "decisionEnrichment" not in pkg.to_dict()


def test_disabled_adapter_no_decision_enrichment():
    base = _pkg(_rc()).to_dict()
    out = _pkg(_rc(), adapter=disabled_adapter()).to_dict()
    assert "decisionEnrichment" not in out
    # Only businessContext may differ (54D); decision enrichment is absent on both paths.
    out.pop("businessContext", None)
    base.pop("businessContext", None)
    assert out == base


def test_enrich_decision_package_noop_without_adapter():
    from decision_intelligence.models import DecisionPackage, DecisionScore, DecisionConfidence, InactionRisk
    score = DecisionScore.compute(impact=5, confidence=5, urgency=5, reversibility=5,
                                  execution_difficulty=5, strategic_alignment=5)
    conf = DecisionConfidence(score=70.0, label="High", forecast_confidence=70.0,
                              entity_confidence=70.0, risk_certainty=70.0,
                              opportunity_quality=70.0, reasons=[])
    inact = InactionRisk("customer_retention_rate", "Stagnation", "", "", "moderate", "Flat.")
    from decision_intelligence.models import DecisionOption
    opt = DecisionOption(title="Invest", rationale="original rationale")
    pkg = DecisionPackage(metric="customer_retention_rate", sufficient=True,
                          recommended_action="Invest", alternative_action="Hold",
                          cost_of_inaction=inact, decision_confidence=conf,
                          decision_score=score, expected_outcome="Good",
                          recommended_option=opt)
    before_rationale = opt.rationale
    enrich_decision_package(pkg, None, metric="customer_retention_rate")
    assert pkg.decision_enrichment is None
    assert opt.rationale == before_rationale


# ── enrichment fires for authored CRM metric ─────────────────────────────────
def test_decision_enrichment_block_attached_for_authored_metric():
    pkg = _pkg(_rc("customer_retention_rate"), adapter=_enabled_adapter())
    assert pkg.decision_enrichment is not None
    de = pkg.decision_enrichment
    assert de["applied"] is True
    assert de["source"] == "decision_enrichment"
    assert de["primaryMetric"]["kpiId"] == "customer_retention_rate"


def test_decision_enrichment_in_to_dict():
    d = _pkg(_rc("customer_retention_rate"), adapter=_enabled_adapter()).to_dict()
    assert "decisionEnrichment" in d
    assert d["decisionEnrichment"]["applied"] is True
    assert d["decisionEnrichment"]["source"] == "decision_enrichment"


def test_concept_match_fires_for_column_name():
    """55B concept-id match path also fires for decision enrichment."""
    pkg = _pkg(_rc("customer_churn_rate"), adapter=_enabled_adapter())
    assert pkg.decision_enrichment is not None
    assert pkg.decision_enrichment["primaryMetric"]["kpiId"] == "customer_churn_rate"


def test_name_match_fires_friendly_name():
    pkg = _pkg(_rc("Customer Retention"), adapter=_enabled_adapter())
    assert pkg.decision_enrichment is not None
    assert pkg.decision_enrichment["primaryMetric"]["name"] == "Customer Retention"


# ── rationale enrichment for sufficient packages ──────────────────────────────
def test_sufficient_package_rationale_enriched():
    """recommended_option.rationale gains the authored meaning clause for sufficient packages."""
    base_opt_rationale = _pkg(_rc("customer_retention_rate")).recommended_option.rationale
    pkg = _pkg(_rc("customer_retention_rate"), adapter=_enabled_adapter())
    enriched_rationale = pkg.recommended_option.rationale
    assert enriched_rationale != base_opt_rationale
    assert enriched_rationale.startswith(base_opt_rationale) or base_opt_rationale in enriched_rationale
    assert "In business terms," in enriched_rationale


def test_rationale_clause_is_authored_meaning():
    """The appended clause is verbatim: 'In business terms, [authored meaning].'"""
    pkg = _pkg(_rc("customer_retention_rate"), adapter=_enabled_adapter())
    rationale = pkg.recommended_option.rationale
    assert "In business terms," in rationale
    # The authored meaning for Customer Retention is "Customers kept"
    assert "Customers kept" in rationale


def test_decision_enrichment_enriched_fields_tracks_rationale():
    pkg = _pkg(_rc("customer_retention_rate"), adapter=_enabled_adapter())
    de = pkg.decision_enrichment
    assert "recommendedOptionRationale" in de["enrichedFields"]


# ── insufficient packages: block only, no rationale change ───────────────────
def test_insufficient_package_gets_enrichment_block():
    pkg = _pkg(_rc_insufficient("customer_retention_rate"), adapter=_enabled_adapter())
    assert pkg.sufficient is False
    assert pkg.decision_enrichment is not None
    assert pkg.decision_enrichment["applied"] is True


def test_insufficient_package_rationale_unchanged():
    """Insufficient package rationale is an honesty guard — it must not be modified."""
    base = _pkg(_rc_insufficient("customer_retention_rate"))
    pkg = _pkg(_rc_insufficient("customer_retention_rate"), adapter=_enabled_adapter())
    assert pkg.sufficient is False
    base_opt = base.recommended_option
    pkg_opt = pkg.recommended_option
    assert pkg_opt.rationale == base_opt.rationale


def test_insufficient_enriched_fields_empty():
    pkg = _pkg(_rc_insufficient("customer_retention_rate"), adapter=_enabled_adapter())
    de = pkg.decision_enrichment
    assert de["enrichedFields"] == []


# ── recommendation ordering and scores unchanged ──────────────────────────────
def test_recommended_action_unchanged():
    base = _pkg(_rc("customer_retention_rate"))
    enriched = _pkg(_rc("customer_retention_rate"), adapter=_enabled_adapter())
    assert enriched.recommended_action == base.recommended_action


def test_alternative_action_unchanged():
    base = _pkg(_rc("customer_retention_rate"))
    enriched = _pkg(_rc("customer_retention_rate"), adapter=_enabled_adapter())
    assert enriched.alternative_action == base.alternative_action


def test_decision_score_non_confidence_dimensions_unchanged():
    # v2.0 Task 13: ``confidence`` (and therefore ``overall``) now legitimately differs with an
    # adapter (traceability is a real, adapter-sensitive factor) — the other five scoring
    # dimensions 55C's enrichment must never touch are still byte-identical.
    base = _pkg(_rc("customer_retention_rate"))
    enriched = _pkg(_rc("customer_retention_rate"), adapter=_enabled_adapter())
    assert enriched.decision_score.impact == base.decision_score.impact
    assert enriched.decision_score.urgency == base.decision_score.urgency
    assert enriched.decision_score.reversibility == base.decision_score.reversibility
    assert enriched.decision_score.execution_difficulty == base.decision_score.execution_difficulty
    assert enriched.decision_score.strategic_alignment == base.decision_score.strategic_alignment


def test_decision_confidence_entity_component_unchanged():
    # v2.0 Task 13: ``traceability`` (and reasons mentioning it) are now intentionally
    # adapter-sensitive; the entity/forecast/risk/opportunity components 55C's enrichment must
    # never touch are still byte-identical.
    base = _pkg(_rc("customer_retention_rate"))
    enriched = _pkg(_rc("customer_retention_rate"), adapter=_enabled_adapter())
    assert enriched.decision_confidence.entity_confidence == base.decision_confidence.entity_confidence
    assert enriched.decision_confidence.forecast_confidence == base.decision_confidence.forecast_confidence
    assert enriched.decision_confidence.risk_certainty == base.decision_confidence.risk_certainty
    assert enriched.decision_confidence.opportunity_quality == base.decision_confidence.opportunity_quality


def test_supporting_evidence_unchanged():
    base = _pkg(_rc("customer_retention_rate"))
    enriched = _pkg(_rc("customer_retention_rate"), adapter=_enabled_adapter())
    assert enriched.supporting_evidence == base.supporting_evidence


def test_opportunities_unchanged():
    base = _pkg(_rc("customer_retention_rate"))
    enriched = _pkg(_rc("customer_retention_rate"), adapter=_enabled_adapter())
    assert [o.to_dict() for o in enriched.opportunities] == [o.to_dict() for o in base.opportunities]


# ── unauthored metric remains a no-op ────────────────────────────────────────
def test_unauthored_metric_revenue_no_decision_enrichment():
    """Revenue is not authored as a CRM KPI — decision_enrichment must not be set."""
    pkg = _pkg(_rc("Revenue"), adapter=_enabled_adapter())
    assert pkg.decision_enrichment is None
    assert "decisionEnrichment" not in pkg.to_dict()


def test_unauthored_metric_revenue_rationale_unchanged():
    base = _pkg(_rc("Revenue"))
    enriched = _pkg(_rc("Revenue"), adapter=_enabled_adapter())
    base_opt = base.recommended_option
    enr_opt = enriched.recommended_option
    assert enr_opt.rationale == base_opt.rationale


# ── zero unsupported statements ───────────────────────────────────────────────
def test_zero_unsupported_statements_retention():
    adapter = _enabled_adapter()
    pkg = _pkg(_rc("customer_retention_rate"), adapter=adapter)
    de = pkg.decision_enrichment
    # The meaning clause appended to rationale must be verbatim-traceable to authored corpus
    if "recommendedOptionRationale" in de["enrichedFields"]:
        base_rationale = _pkg(_rc("customer_retention_rate")).recommended_option.rationale
        added = pkg.recommended_option.rationale[len(base_rationale):]
        if added.strip():
            # Strip the appended clause structure (" In business terms, [meaning].")
            corpus = _authored_corpus(adapter)
            clause = added.strip().lstrip(".")
            core = clause.replace("In business terms,", "").strip().rstrip(".")
            assert core in corpus, f"Added clause '{core}' not found in authored corpus"


def test_zero_unsupported_statements_churn():
    adapter = _enabled_adapter()
    pkg = _pkg(_rc("customer_churn_rate"), adapter=adapter)
    de = pkg.decision_enrichment
    assert de is not None
    corpus = _authored_corpus(adapter)
    # The business meaning in the block must be authored
    meaning = de.get("primaryMetric", {}).get("businessMeaning", "")
    if meaning:
        assert meaning in corpus or meaning.rstrip(".") in corpus


# ── determinism ───────────────────────────────────────────────────────────────
def test_decision_enrichment_deterministic():
    adapter = _enabled_adapter()
    a = _pkg(_rc("customer_retention_rate"), adapter=adapter).to_dict()
    b = _pkg(_rc("customer_retention_rate"), adapter=adapter).to_dict()
    assert a == b


def test_decision_enrichment_deterministic_churn():
    adapter = _enabled_adapter()
    a = _pkg(_rc("customer_churn_rate"), adapter=adapter).to_dict()
    b = _pkg(_rc("customer_churn_rate"), adapter=adapter).to_dict()
    assert a == b


# ── rationale idempotence ─────────────────────────────────────────────────────
def test_rationale_enrichment_idempotent():
    """Calling enrich_decision_package twice must not double-append the clause."""
    pkg = _pkg(_rc("customer_retention_rate"), adapter=_enabled_adapter())
    first_rationale = pkg.recommended_option.rationale
    adapter = _enabled_adapter()
    from narrative_enrichment import enrich_decision_package
    enrich_decision_package(pkg, adapter, metric="customer_retention_rate")
    assert pkg.recommended_option.rationale == first_rationale


# ── block structure ───────────────────────────────────────────────────────────
def test_decision_enrichment_block_has_primary_metric_fields():
    de = _pkg(_rc("customer_retention_rate"), adapter=_enabled_adapter()).decision_enrichment
    pm = de["primaryMetric"]
    assert pm["kpiId"] == "customer_retention_rate"
    assert pm["conceptId"] == "customer_retention_rate"
    assert pm["name"] == "Customer Retention"
    assert pm["businessMeaning"]
    assert isinstance(pm["direction"], str)


def test_decision_enrichment_block_has_authored_executive_decisions():
    de = _pkg(_rc("customer_retention_rate"), adapter=_enabled_adapter()).decision_enrichment
    assert de["executiveDecisions"]
    for d in de["executiveDecisions"]:
        assert d["decision"]


def test_decision_enrichment_block_has_business_rules():
    de = _pkg(_rc("customer_retention_rate"), adapter=_enabled_adapter()).decision_enrichment
    assert "businessRules" in de


def test_decision_enrichment_block_has_relationships():
    de = _pkg(_rc("customer_retention_rate"), adapter=_enabled_adapter()).decision_enrichment
    assert "relationships" in de


# ── coverage: multiple authored CRM metrics ───────────────────────────────────
def test_decision_enrichment_coverage_crm_metrics():
    adapter = _enabled_adapter()
    authored_metrics = [
        "customer_retention_rate", "customer_churn_rate", "net_promoter_score",
        "customer_satisfaction", "lead_conversion",
    ]
    for metric in authored_metrics:
        pkg = _pkg(_rc(metric), adapter=adapter)
        assert pkg.decision_enrichment is not None, f"Expected enrichment for metric '{metric}'"
        assert pkg.decision_enrichment["applied"] is True
