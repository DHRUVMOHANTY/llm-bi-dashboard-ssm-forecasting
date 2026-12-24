"""
Phase 55A — Narrative Enrichment tests.

The first phase where Enterprise Knowledge influences runtime narrative *wording*. Guarantees:
  * adapter absent / disabled / low-confidence, or an unauthored primary metric → the narrative is
    **byte-identical** to pre-55A;
  * when the primary metric IS authored, enrichment appends authored, definitional semantics scoped
    to that metric — the archetype / headline / decision / confidence / numbers / ordering unchanged;
  * every appended fragment is verbatim-traceable to an authored string (0 unsupported statements);
  * fully deterministic (two runs identical); evidence stays first.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

import enterprise_knowledge as ek
from enterprise_knowledge.context import disabled_adapter, narrative_adapter_for
from executive_narrative import build_narrative_authority
from narrative_enrichment import (
    build_enrichment, enrich_narrative_authority, enrichment_metrics, unsupported_statement_count,
)
from narrative_enrichment.enrich import _rationale_bullets
from entity_intelligence.models import (
    AttributionResult, EntityOpportunity, EntityRootCause, GrowthStasisFinding, MemberChange,
    RootCauseChain,
)

CRM_COLS = ["customer_churn_rate", "customer_retention_rate", "customer_lifetime_value",
            "net_promoter_score", "sales_win_rate", "lead_conversion", "opportunity"]
CRM_TABLES = ["crm", "opportunities", "cases"]

_VERDICT_KEYS = {"archetype", "legacyArchetype", "headline", "executivePosition",
                 "rootCauseSummary", "decision", "confidence", "rationale"}


def _decision_verdict_unchanged(d: dict, base: dict) -> bool:
    """v1.2 Task 2/7: ``decision.optionA`` is now intentionally domain-aware (resolved from the
    SAME adapter 55A enrichment already reads) on a strategic_stagnation verdict — a legitimate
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


# ── a fully controlled fake adapter (deterministic unit tests) ────────────────
def _lin(pack="generic/hpcl_refinery"):
    return {"knowledgePack": pack}


class _FakeAdapter:
    """Mimics the Phase 54B adapter public interface with fixed authored refinery content whose
    primary KPI name is 'Gross Refining Margin' (concept id 'grm')."""

    is_available = True

    def confidence(self):
        return 0.91

    def business_domain(self):
        return SimpleNamespace(domain="refinery", label="Refinery",
                               to_dict=lambda: {"lineage": _lin()})

    def executive_reasoning(self):
        return (
            SimpleNamespace(kpi_id="grm", concept_id="grm",
                            business_meaning="The spread between product value and crude cost",
                            business_impact="The primary driver of refinery profitability", lineage=_lin()),
            SimpleNamespace(kpi_id="throughput", concept_id="throughput",
                            business_meaning="How much crude the refinery actually ran",
                            business_impact="", lineage=_lin()),
        )

    def resolved_kpis(self):
        return (
            SimpleNamespace(id="grm", name="Gross Refining Margin", concept_id="grm",
                            direction="higher_is_better", lineage=_lin()),
            SimpleNamespace(id="throughput", name="Refinery Throughput", concept_id="throughput",
                            direction="higher_is_better", lineage=_lin()),
        )

    def business_rules(self):
        return (SimpleNamespace(id="r1", concept_id="grm", severity="critical",
                                message="GRM below zero indicates uneconomic crude runs", lineage=_lin()),
                SimpleNamespace(id="r2", concept_id="throughput", severity="info",
                                message="throughput unrelated rule", lineage=_lin()))

    def relationships(self):
        return (SimpleNamespace(from_concept="crude_cost", to_concept="grm",
                                description="Crude cost compresses the refining margin", lineage=_lin()),
                SimpleNamespace(from_concept="a", to_concept="b",
                                description="unrelated relationship", lineage=_lin()))

    def executive_decisions(self):
        return (SimpleNamespace(decision="Re-optimise the crude slate", trigger="margin compression",
                                source_kpi="grm", lineage=_lin()),
                SimpleNamespace(decision="unrelated decision", trigger="", source_kpi="throughput",
                                lineage=_lin()))

    def narrative_hints(self):
        return SimpleNamespace(subject_singular="refinery", subject_plural="refineries",
                               metric_noun="margin", motifs=("throughput", "spread"),
                               templates=(("lead", "Margin moved on {driver}"),))


# ── byte-identical: absent / disabled / low-confidence / unauthored metric ───
def test_no_adapter_is_byte_identical():
    d = build_narrative_authority(_rc(), legacy_hint="turnaround").to_dict()
    assert "narrativeEnrichment" not in d and "businessContext" not in d
    assert set(d) == _VERDICT_KEYS


def test_disabled_adapter_identical_to_no_adapter():
    base = build_narrative_authority(_rc(), legacy_hint="turnaround").to_dict()
    dis = build_narrative_authority(_rc(), legacy_hint="turnaround",
                                    adapter=disabled_adapter()).to_dict()
    assert dis == base


def test_low_confidence_adapter_identical():
    weak = narrative_adapter_for(["zzz1", "zzz2"], tables=["nothing"], force_enabled=True)
    base = build_narrative_authority(_rc()).to_dict()
    assert build_narrative_authority(_rc(), adapter=weak).to_dict() == base


def test_unauthored_primary_metric_no_wording_change():
    # "Revenue" is not authored as a KPI in the CRM pack → no wording enrichment fires;
    # only the 54C additive businessContext key appears, wording is byte-identical.
    base = build_narrative_authority(_rc("Revenue")).to_dict()
    d = build_narrative_authority(_rc("Revenue"), adapter=_enabled_adapter()).to_dict()
    assert "narrativeEnrichment" not in d
    assert _decision_verdict_unchanged(d, base)
    for k in _VERDICT_KEYS - {"decision"}:
        assert d[k] == base[k]


# ── enabled adapter + authored metric: verdict unchanged, wording enriched ────
def test_authored_metric_enriches_wording_verdict_unchanged():
    base = build_narrative_authority(_rc("Customer Retention")).to_dict()
    d = build_narrative_authority(_rc("Customer Retention"), adapter=_enabled_adapter()).to_dict()
    # verdict identical
    for k in ("archetype", "legacyArchetype", "headline", "confidence", "rootCauseSummary"):
        assert d[k] == base[k]
    assert _decision_verdict_unchanged(d, base)
    ne = d["narrativeEnrichment"]
    assert ne["source"] == "narrative_enrichment" and ne["applied"] is True
    assert ne["domain"] == "crm" and ne["knowledgePack"] == "generic/crm"
    assert ne["primaryMetric"]["name"] == "Customer Retention"
    # wording enriched additively: evidence rationale preserved as prefix, bounded number of bullets
    assert d["rationale"][: len(base["rationale"])] == base["rationale"]
    assert len(d["rationale"]) > len(base["rationale"])
    assert len(d["rationale"]) - len(base["rationale"]) <= 1 + 2 + 2 + 2   # meaning+dec+rules+rels caps
    # position gets one appended definitional clause; the evidence prefix is preserved verbatim
    assert d["executivePosition"].startswith(base["executivePosition"])
    assert "In business terms," in d["executivePosition"]
    assert "executivePosition" in ne["enrichedFields"] and "rationale" in ne["enrichedFields"]


# ── 0 unsupported statements (every appended bullet is authored-traceable) ────
def test_no_unsupported_statements_real_crm():
    adapter = _enabled_adapter()
    base = build_narrative_authority(_rc("Customer Retention")).to_dict()["rationale"]
    d = build_narrative_authority(_rc("Customer Retention"), adapter=adapter).to_dict()
    added = d["rationale"][len(base):]
    assert added, "enrichment should append at least one authored bullet"
    assert unsupported_statement_count(added, adapter) == 0


def test_no_unsupported_statements_fake():
    fake = _FakeAdapter()
    block = build_enrichment("Gross Refining Margin", fake)
    added = _rationale_bullets(block)
    assert added
    assert unsupported_statement_count(added, fake) == 0


# ── scoping: only the primary metric's authored items are used ────────────────
def test_enrichment_is_scoped_to_primary_metric():
    block = build_enrichment("Gross Refining Margin", _FakeAdapter())
    assert block["primaryMetric"]["conceptId"] == "grm"
    # only grm-keyed decision / rule / relationship, never the unrelated 'throughput' ones
    assert [d["decision"] for d in block["executiveDecisions"]] == ["Re-optimise the crude slate"]
    assert [r["id"] for r in block["businessRules"]] == ["r1"]
    assert [r["from"] for r in block["relationships"]] == ["crude_cost"]


def test_unauthored_metric_builds_no_block():
    assert build_enrichment("Nonexistent Metric", _FakeAdapter()) is None


# ── determinism ───────────────────────────────────────────────────────────────
def test_enrichment_is_deterministic():
    a = build_narrative_authority(_rc("Customer Retention"), adapter=_enabled_adapter()).to_dict()
    b = build_narrative_authority(_rc("Customer Retention"), adapter=_enabled_adapter()).to_dict()
    assert a == b


# ── position enrichment preserves the evidence sentence verbatim (fake) ───────
def test_position_appends_clause_and_preserves_evidence():
    auth = SimpleNamespace(rationale=["Evidence bullet."],
                           executive_position="Gross Refining Margin fell 8% year over year.")
    enrich_narrative_authority(auth, _FakeAdapter(), metric="Gross Refining Margin")
    assert auth.executive_position.startswith("Gross Refining Margin fell 8% year over year.")
    assert "In business terms, The spread between product value and crude cost" in auth.executive_position
    # idempotent: a second pass does not double-append
    before = auth.executive_position
    enrich_narrative_authority(auth, _FakeAdapter(), metric="Gross Refining Margin")
    assert auth.executive_position == before


# ── benchmark metric shape ────────────────────────────────────────────────────
def test_enrichment_metrics_report():
    adapter = _enabled_adapter()
    base = build_narrative_authority(_rc("Customer Retention")).to_dict()
    after = build_narrative_authority(_rc("Customer Retention"), adapter=adapter).to_dict()
    added = after["rationale"][len(base["rationale"]):]
    m = enrichment_metrics(base, after, adapter, added)
    assert m["unsupportedStatements"] == 0
    assert m["businessTermMarkersAfter"] > m["businessTermMarkersBefore"]
    assert m["rationaleBulletsAfter"] > m["rationaleBulletsBefore"]
