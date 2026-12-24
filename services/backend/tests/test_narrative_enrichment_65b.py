"""
Phase 65B — Business Reasoning Engine tests.

Audit finding (Phase 65B audit): several authored KPI-reasoning fields — ``typical_causes``,
``operational_meaning``, ``leading_indicators``, ``lagging_indicators``, ``narrative_trigger`` —
were parsed all the way from pack JSON to the Phase 54B adapter DTO
(``enterprise_knowledge/context/narrative_adapter.py::BusinessReasoningContext``) but
``narrative_enrichment.build_enrichment()`` never surfaced them — dead authored data. 65B:

  * Surfaces those fields on ``block["primaryMetric"]`` (additive; existing keys unchanged).
  * Uses ``typical_causes`` to give Risk/Recommendation enrichment a "cause" clause, not just a
    "meaning" clause — closer to the brief's FIX 4 example ("if activation weakens, premium-fuel
    sales are likely to soften...").
  * Uses the authored ``executive_decision`` (already reachable via ``adapter.executive_decisions()``,
    but never consumed by Risk/Recommendation in Phase 65A) to give ``risk.mitigation`` /
    ``rec.rationale`` a domain-specific action clause ("Scale the campaigns that clear the hurdle
    rate; kill the rest.") instead of only generic engine-authored phrasing.
  * Closes the last unwired surface: ``analysis_planner.briefing.ExecutiveBriefing`` (the Phase 27
    "senior analyst" autonomous-mode briefing) gets the same additive ``enrich_briefing()`` other
    surfaces already have.

All established guarantees are preserved:
  * No adapter / disabled adapter → byte-identical.
  * Unauthored metric → no-op.
  * Severity/confidence/score/type/evidence (risk) and action/type/urgency/impact/confidence/
    score/supporting_* (recommendation) and headline/complication/outlook/priorities (briefing)
    are never changed.
  * Every appended fragment is verbatim-traceable to authored text (zero unsupported statements).
  * Idempotent. Deterministic.
"""

from __future__ import annotations

import pytest

import enterprise_knowledge as ek
from enterprise_knowledge.context import disabled_adapter, narrative_adapter_for
from narrative_enrichment import build_enrichment, enrich_briefing, enrich_recommendation, enrich_risk
from narrative_enrichment.enrich import _authored_corpus
from analysis_planner.models import ExecutiveBriefing
from analysis_planner.briefing import build_briefing
from recommendation_engine.models import Recommendation
from risk_engine.models import Risk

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


def _enabled_adapter():
    return narrative_adapter_for(CRM_COLS, tables=CRM_TABLES, org="generic", force_enabled=True)


def _risk(metric="customer_retention_rate", **kw) -> Risk:
    base = dict(title=f"{metric} outlook depends on X", type="forecast", severity=0.6,
                confidence=0.7, score=0.42, evidence=["X contributed 62% of the change."],
                impact=f"{metric} would be materially reduced if X slows.",
                mitigation=f"Broaden {metric} growth beyond X.", timeframe="over the next 12 months",
                metric=metric, driver_ref="X")
    base.update(kw)
    return Risk(**base)


def _rec(metric="customer_retention_rate", **kw) -> Recommendation:
    base = dict(title=f"Accelerate {metric} growth", type="growth", metric=metric,
                action=f"Increase investment in X to compound its contribution to {metric}.",
                rationale=f"X contributed 62% of {metric} growth and the outlook is positive.",
                expected_impact="Sustains the projected growth.", urgency="high",
                impact=0.6, confidence=0.7, score=0.42)
    base.update(kw)
    return Recommendation(**base)


# ── build_enrichment surfaces the previously-dead authored fields ────────────
def test_build_enrichment_surfaces_typical_causes():
    block = build_enrichment("customer_retention_rate", _enabled_adapter())
    pm = block["primaryMetric"]
    assert pm["typicalCauses"] == "Satisfaction, value, service, competition."


def test_build_enrichment_surfaces_operational_meaning():
    block = build_enrichment("customer_retention_rate", _enabled_adapter())
    assert block["primaryMetric"]["operationalMeaning"]


def test_build_enrichment_surfaces_leading_lagging_indicators():
    block = build_enrichment("customer_retention_rate", _enabled_adapter())
    pm = block["primaryMetric"]
    assert "customer_satisfaction" in pm["leadingIndicators"]
    assert "customer_lifetime_value" in pm["laggingIndicators"]


def test_build_enrichment_surfaces_narrative_trigger():
    block = build_enrichment("customer_retention_rate", _enabled_adapter())
    assert block["primaryMetric"]["narrativeTrigger"]


def test_build_enrichment_existing_keys_unaffected():
    """65B adds keys; it must not change any pre-existing key's value."""
    block = build_enrichment("customer_retention_rate", _enabled_adapter())
    pm = block["primaryMetric"]
    assert pm["businessMeaning"] == "Customers kept."
    assert pm["kpiId"] == "customer_retention_rate"
    assert pm["name"] == "Customer Retention"


# ── risk: mitigation gains an authored "Recommended action" clause ───────────
def test_risk_mitigation_noop_without_adapter():
    r = _risk("customer_retention_rate")
    before = r.mitigation
    enrich_risk(r, None)
    assert r.mitigation == before


def test_risk_mitigation_gains_authored_decision_clause():
    base_mitigation = _risk("customer_retention_rate").mitigation
    r = _risk("customer_retention_rate")
    enrich_risk(r, _enabled_adapter())
    assert r.mitigation != base_mitigation
    assert r.mitigation.startswith(base_mitigation)
    assert "Recommended action —" in r.mitigation
    assert "Invest in the segments with the best retained value" in r.mitigation


def test_risk_mitigation_idempotent():
    r = _risk("customer_retention_rate")
    adapter = _enabled_adapter()
    enrich_risk(r, adapter)
    first = r.mitigation
    enrich_risk(r, adapter)
    assert r.mitigation == first


def test_risk_impact_now_carries_typical_cause():
    """65B: the meaning clause is extended with the authored typical-cause text."""
    r = _risk("customer_retention_rate")
    enrich_risk(r, _enabled_adapter())
    assert "Typically driven by Satisfaction, value, service, competition." in r.impact


def test_risk_severity_confidence_score_type_evidence_unchanged():
    r = _risk("customer_retention_rate")
    before = (r.severity, r.confidence, r.score, r.type, list(r.evidence))
    enrich_risk(r, _enabled_adapter())
    after = (r.severity, r.confidence, r.score, r.type, list(r.evidence))
    assert after == before


def test_risk_unauthored_metric_mitigation_unchanged():
    r = _risk("Revenue")
    before = r.mitigation
    enrich_risk(r, _enabled_adapter())
    assert r.mitigation == before


# ── recommendation: rationale gains authored cause + decision clauses ────────
def test_recommendation_rationale_gains_cause_and_decision_clauses():
    base_rationale = _rec("customer_retention_rate").rationale
    rec = _rec("customer_retention_rate")
    enrich_recommendation(rec, _enabled_adapter())
    assert rec.rationale.startswith(base_rationale)
    assert "Typically driven by Satisfaction, value, service, competition." in rec.rationale
    assert "Recommended action — Invest in the segments with the best retained value" in rec.rationale


def test_recommendation_rationale_idempotent_with_both_clauses():
    rec = _rec("customer_retention_rate")
    adapter = _enabled_adapter()
    enrich_recommendation(rec, adapter)
    first = rec.rationale
    enrich_recommendation(rec, adapter)
    assert rec.rationale == first


def test_recommendation_action_never_touched_by_decision_clause():
    """The authored executive_decision text must never leak into `action` — only `rationale`."""
    base_action = _rec("customer_retention_rate").action
    rec = _rec("customer_retention_rate")
    enrich_recommendation(rec, _enabled_adapter())
    assert rec.action == base_action


def test_recommendation_domain_specific_vocabulary_marketing():
    """FIX 3 (brief): recommendations should carry domain-specific action language, not only
    generic templates. Marketing's authored executive_decision for campaign_roi is a concrete,
    domain-specific instruction."""
    cols = ["campaign_roi", "marketing_roi", "campaign_conversion_rate", "click_through_rate",
            "return_on_ad_spend"]
    adapter = narrative_adapter_for(cols, tables=["campaigns"], org="generic", force_enabled=True)
    rec = _rec("campaign_roi", rationale="X contributed 62% of campaign_roi growth.")
    enrich_recommendation(rec, adapter)
    assert "Scale the campaigns that clear the hurdle rate" in rec.rationale


# ── zero unsupported statements (multi-clause aware) ──────────────────────────
def _assert_added_text_is_authored(added: str, corpus: str) -> None:
    if not added:
        return
    text = added
    for prefix in ("In business terms,", "Typically driven by", "Recommended action —"):
        text = text.replace(prefix, "")
    pieces = [p.strip().rstrip(".") for p in text.split(". ") if p.strip()]
    assert pieces
    for p in pieces:
        assert p in corpus, f"'{p}' not found in authored corpus"


def test_risk_zero_unsupported_statements_with_cause_and_decision():
    adapter = _enabled_adapter()
    r = _risk("customer_retention_rate")
    base_impact = _risk("customer_retention_rate").impact
    base_mitigation = _risk("customer_retention_rate").mitigation
    enrich_risk(r, adapter)
    corpus = _authored_corpus(adapter)
    _assert_added_text_is_authored(r.impact[len(base_impact):].strip(), corpus)
    _assert_added_text_is_authored(r.mitigation[len(base_mitigation):].strip(), corpus)


def test_recommendation_zero_unsupported_statements_with_cause_and_decision():
    adapter = _enabled_adapter()
    rec = _rec("customer_retention_rate")
    base_rationale = _rec("customer_retention_rate").rationale
    enrich_recommendation(rec, adapter)
    corpus = _authored_corpus(adapter)
    _assert_added_text_is_authored(rec.rationale[len(base_rationale):].strip(), corpus)


# ── executive briefing enrichment (FIX 6) ─────────────────────────────────────
def _briefing(**kw) -> ExecutiveBriefing:
    base = dict(headline="Customer Retention rose 4.2% year-over-year, leading a broadly "
                          "positive period.",
                situation="The business is in a position of strength. 1 strategic metric moved "
                          "materially this period.",
                complication="No acute risks are evident; the priority is sustaining the "
                             "current trajectory.",
                outlook="Continued monitoring will confirm whether the current trajectory "
                        "holds into next period.",
                priorities=["Invest further in the leading segment."], autonomous=True)
    base.update(kw)
    return ExecutiveBriefing(**base)


def test_briefing_noop_without_adapter():
    b = _briefing()
    before = b.model_copy(deep=True)
    enrich_briefing(b, None, metric="customer_retention_rate")
    assert b == before
    assert b.business_context is None


def test_briefing_noop_with_disabled_adapter():
    b = _briefing()
    before = b.model_copy(deep=True)
    enrich_briefing(b, disabled_adapter(), metric="customer_retention_rate")
    assert b == before


def test_briefing_situation_gains_authored_clause():
    base_situation = _briefing().situation
    b = _briefing()
    enrich_briefing(b, _enabled_adapter(), metric="customer_retention_rate")
    assert b.situation != base_situation
    assert b.situation.startswith(base_situation)
    assert "Customers kept" in b.situation


def test_briefing_headline_complication_outlook_priorities_unchanged():
    b = _briefing()
    before = (b.headline, b.complication, b.outlook, list(b.priorities))
    enrich_briefing(b, _enabled_adapter(), metric="customer_retention_rate")
    after = (b.headline, b.complication, b.outlook, list(b.priorities))
    assert after == before


def test_briefing_unauthored_metric_noop():
    b = _briefing()
    before = b.model_copy(deep=True)
    enrich_briefing(b, _enabled_adapter(), metric="Revenue")
    assert b == before


def test_briefing_idempotent():
    b = _briefing()
    adapter = _enabled_adapter()
    enrich_briefing(b, adapter, metric="customer_retention_rate")
    first = b.situation
    enrich_briefing(b, adapter, metric="customer_retention_rate")
    assert b.situation == first


def test_briefing_business_context_attached():
    b = _briefing()
    enrich_briefing(b, _enabled_adapter(), metric="customer_retention_rate")
    assert b.business_context is not None
    assert b.business_context["source"] == "briefing_enrichment"
    assert b.business_context["applied"] is True


# ── engine-level wiring: build_briefing accepts adapter, byte-identical without it ──
def test_build_briefing_byte_identical_without_adapter():
    class _Insight:
        metric = "customer_retention_rate"
        magnitude_pct = 4.2
        severity = "positive"
        polarity = "positive"
        observation = "Customer Retention rose 4.2%."

    a = build_briefing(None, [_Insight()], [])
    b = build_briefing(None, [_Insight()], [], adapter=None)
    assert a.model_dump() == b.model_dump()


def test_build_briefing_enriches_when_adapter_supplied():
    class _Insight:
        metric = "customer_retention_rate"
        magnitude_pct = 4.2
        severity = "positive"
        polarity = "positive"
        observation = "Customer Retention rose 4.2%."

    briefing = build_briefing(None, [_Insight()], [], adapter=_enabled_adapter())
    assert briefing.business_context is not None
    assert "Customers kept" in briefing.situation
