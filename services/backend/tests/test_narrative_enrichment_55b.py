"""
Phase 55B — Concept-Based Narrative Enrichment tests.

55B replaces exact-KPI-name-only matching (55A) with a two-pass lookup:
  1. Name match (55A, backward-compatible).
  2. Concept-id normalised match — underscores → spaces, lowercased — so a raw column name
     like ``"customer_retention_rate"`` finds the KPI with concept_id ``"customer_retention_rate"``
     even though its authored name is ``"Customer Retention"``.

Guarantees preserved from 55A:
  * Still byte-identical when adapter absent / disabled / low-confidence.
  * Still a no-op for metrics whose concept is not in the pack (e.g. "Revenue" in CRM).
  * Still 0 unsupported statements.
  * Still deterministic.
  * Name-match path (55A) still works unchanged.
New guarantee (55B):
  * A raw-column-name metric that maps to an authored concept_id enriches in the same way as
    the friendly KPI name for that concept.
"""

from __future__ import annotations

import pytest

import enterprise_knowledge as ek
from enterprise_knowledge.context import narrative_adapter_for
from executive_narrative import build_narrative_authority
from narrative_enrichment import build_enrichment, unsupported_statement_count
from narrative_enrichment.enrich import _normalize
from entity_intelligence.models import (
    AttributionResult, EntityOpportunity, EntityRootCause, GrowthStasisFinding, MemberChange,
    RootCauseChain,
)

CRM_COLS = ["customer_churn_rate", "customer_retention_rate", "customer_lifetime_value",
            "net_promoter_score", "sales_win_rate", "lead_conversion", "opportunity",
            "customer_satisfaction", "complaint_rate", "first_contact_resolution"]
CRM_TABLES = ["crm", "opportunities", "cases"]

_VERDICT_KEYS = {"archetype", "legacyArchetype", "headline", "executivePosition",
                 "rootCauseSummary", "decision", "confidence", "rationale"}


def _decision_verdict_unchanged(d: dict, base: dict) -> bool:
    """v1.2 Task 2/7: ``decision.optionA`` is now intentionally domain-aware (resolved from the
    SAME adapter this enrichment already reads) on a strategic_stagnation verdict — a legitimate
    wording difference, not a verdict change. Every other decision field (chosen/optionB/reason/
    supporting) must still be byte-identical; that is the real invariant this helper protects."""
    dd, bd = dict(d["decision"]), dict(base["decision"])
    dd.pop("optionA", None)
    bd.pop("optionA", None)
    return dd == bd


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.delenv("EKL_NARRATIVE_ADAPTER", raising=False)
    ek.reset_indexes()
    ek.reload_store()
    yield


def _rc(metric="Revenue"):
    return EntityRootCause(
        metric=metric,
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


# ── _normalize helper ─────────────────────────────────────────────────────────
def test_normalize_underscores_to_spaces():
    assert _normalize("customer_retention_rate") == "customer retention rate"
    assert _normalize("gross_refining_margin") == "gross refining margin"
    assert _normalize("Net Promoter Score") == "net promoter score"
    assert _normalize("net_promoter_score") == "net promoter score"


# ── concept-based match fires on column-name style metrics ────────────────────
def test_column_name_retention_rate_enriches():
    adapter = _enabled_adapter()
    d = build_narrative_authority(_rc("customer_retention_rate"), adapter=adapter).to_dict()
    assert "narrativeEnrichment" in d
    assert d["narrativeEnrichment"]["applied"] is True
    assert d["narrativeEnrichment"]["primaryMetric"]["kpiId"] == "customer_retention_rate"


def test_column_name_churn_rate_enriches():
    adapter = _enabled_adapter()
    d = build_narrative_authority(_rc("customer_churn_rate"), adapter=adapter).to_dict()
    assert "narrativeEnrichment" in d
    assert d["narrativeEnrichment"]["primaryMetric"]["kpiId"] == "customer_churn_rate"


def test_column_name_nps_enriches():
    adapter = _enabled_adapter()
    d = build_narrative_authority(_rc("net_promoter_score"), adapter=adapter).to_dict()
    assert "narrativeEnrichment" in d
    assert d["narrativeEnrichment"]["primaryMetric"]["kpiId"] == "net_promoter_score"


def test_column_name_satisfaction_enriches():
    adapter = _enabled_adapter()
    d = build_narrative_authority(_rc("customer_satisfaction"), adapter=adapter).to_dict()
    assert "narrativeEnrichment" in d
    assert d["narrativeEnrichment"]["primaryMetric"]["kpiId"] == "customer_satisfaction"


def test_column_name_lead_conversion_enriches():
    adapter = _enabled_adapter()
    d = build_narrative_authority(_rc("lead_conversion"), adapter=adapter).to_dict()
    assert "narrativeEnrichment" in d
    assert d["narrativeEnrichment"]["primaryMetric"]["kpiId"] == "lead_conversion"


# ── concept match and name match produce the same enrichment block ────────────
def test_concept_and_name_match_same_kpi():
    """Column-name 'customer_retention_rate' and friendly name 'Customer Retention' resolve to the
    same KPI (customer_retention_rate) so they produce the same enrichment content."""
    adapter = _enabled_adapter()
    by_col = build_enrichment("customer_retention_rate", adapter)
    by_name = build_enrichment("Customer Retention", adapter)
    assert by_col is not None and by_name is not None
    assert by_col["primaryMetric"]["kpiId"] == by_name["primaryMetric"]["kpiId"]
    assert by_col["primaryMetric"]["name"] == by_name["primaryMetric"]["name"]
    assert by_col["executiveDecisions"] == by_name["executiveDecisions"]
    assert by_col["businessRules"] == by_name["businessRules"]
    assert by_col["relationships"] == by_name["relationships"]


def test_concept_and_name_match_identical_rationale_bullets():
    adapter = _enabled_adapter()
    d_col = build_narrative_authority(_rc("customer_retention_rate"), adapter=adapter).to_dict()
    d_name = build_narrative_authority(_rc("Customer Retention"), adapter=adapter).to_dict()
    # authored bullets appended after the governance evidence bullet must be identical
    assert d_col["rationale"][1:] == d_name["rationale"][1:]
    # the base executive_position differs (it embeds the metric name) but both get the same
    # authored definitional clause appended — that clause is what 55B must produce consistently
    assert "In business terms, Customers kept." in d_col["executivePosition"]
    assert "In business terms, Customers kept." in d_name["executivePosition"]


# ── 55A backward compatibility ────────────────────────────────────────────────
def test_55a_name_match_unchanged():
    """The 55A exact-name-match path still fires correctly after 55B addition."""
    adapter = _enabled_adapter()
    d = build_narrative_authority(_rc("Customer Retention"), adapter=adapter).to_dict()
    assert "narrativeEnrichment" in d
    assert d["narrativeEnrichment"]["primaryMetric"]["name"] == "Customer Retention"
    assert d["narrativeEnrichment"]["applied"] is True


def test_55a_verdict_still_unchanged_under_concept_match():
    """55B enrichment, like 55A, must not change any verdict-bearing field."""
    base = build_narrative_authority(_rc("customer_churn_rate")).to_dict()
    adapter = _enabled_adapter()
    d = build_narrative_authority(_rc("customer_churn_rate"), adapter=adapter).to_dict()
    for k in ("archetype", "legacyArchetype", "headline", "confidence", "rootCauseSummary"):
        assert d[k] == base[k]
    assert _decision_verdict_unchanged(d, base)
    # rationale evidence bullet preserved as prefix
    assert d["rationale"][:len(base["rationale"])] == base["rationale"]


# ── revenue still a no-op (concept not in CRM KPIs) ──────────────────────────
def test_revenue_column_name_noop_in_crm():
    """'revenue' as a column name — concept_id 'revenue' is not authored in the CRM pack."""
    base = build_narrative_authority(_rc("revenue")).to_dict()
    d = build_narrative_authority(_rc("revenue"), adapter=_enabled_adapter()).to_dict()
    assert "narrativeEnrichment" not in d
    assert _decision_verdict_unchanged(d, base)
    for k in _VERDICT_KEYS - {"decision"}:
        assert d[k] == base[k]


# ── zero unsupported statements (concept-based path) ─────────────────────────
def test_no_unsupported_concept_match_churn():
    adapter = _enabled_adapter()
    base_r = build_narrative_authority(_rc("customer_churn_rate")).to_dict()["rationale"]
    after = build_narrative_authority(_rc("customer_churn_rate"), adapter=adapter).to_dict()
    added = after["rationale"][len(base_r):]
    assert added, "concept-based enrichment must append at least one authored bullet"
    assert unsupported_statement_count(added, adapter) == 0


def test_no_unsupported_concept_match_nps():
    adapter = _enabled_adapter()
    base_r = build_narrative_authority(_rc("net_promoter_score")).to_dict()["rationale"]
    after = build_narrative_authority(_rc("net_promoter_score"), adapter=adapter).to_dict()
    added = after["rationale"][len(base_r):]
    assert added
    assert unsupported_statement_count(added, adapter) == 0


# ── determinism ───────────────────────────────────────────────────────────────
def test_concept_match_deterministic():
    adapter = _enabled_adapter()
    a = build_narrative_authority(_rc("customer_churn_rate"), adapter=adapter).to_dict()
    b = build_narrative_authority(_rc("customer_churn_rate"), adapter=adapter).to_dict()
    assert a == b


# ── build_enrichment concept path ─────────────────────────────────────────────
def test_build_enrichment_column_name_returns_block():
    adapter = _enabled_adapter()
    block = build_enrichment("customer_retention_rate", adapter)
    assert block is not None
    assert block["source"] == "narrative_enrichment"
    assert block["applied"] is True
    assert block["domain"] == "crm"
    assert block["primaryMetric"]["kpiId"] == "customer_retention_rate"
    assert block["primaryMetric"]["conceptId"] == "customer_retention_rate"


def test_build_enrichment_column_still_none_for_unknown():
    adapter = _enabled_adapter()
    assert build_enrichment("some_unknown_metric", adapter) is None
    assert build_enrichment("revenue", adapter) is None


# ── coverage improvement over 55A ────────────────────────────────────────────
def test_coverage_improvement_column_names():
    """Column-name metrics that 55A would have missed now resolve via concept_id."""
    adapter = _enabled_adapter()
    # All of these are raw column names that would NOT match any CRM KPI name literally:
    column_names = [
        "customer_retention_rate",   # KPI name: "Customer Retention"
        "customer_churn_rate",       # KPI name: "Customer Churn"
        "net_promoter_score",        # KPI name: "Net Promoter Score" ← actually matches by name too
        "customer_satisfaction",     # KPI name: "Customer Satisfaction" ← matches by name too
        "lead_conversion",           # KPI name: "Lead Conversion" ← matches by name too
        "sales_win_rate",            # KPI name: "Sales Win Rate" ← matches by name too
        "customer_lifetime_value",   # KPI name: "Customer Lifetime Value" ← matches by name too
    ]
    for col in column_names:
        block = build_enrichment(col, adapter)
        assert block is not None, f"Expected enrichment block for column '{col}'"
