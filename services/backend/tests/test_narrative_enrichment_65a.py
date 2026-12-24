"""
Phase 65A — Risk & Recommendation Enrichment tests.

Audit finding (Phase 65A audit): the perceived "retail reasoning is stronger" gap was NOT a
knowledge-pack content asymmetry — it was that only Decision Intelligence (Phase 54D/55C) ever
consulted the Narrative Adapter. risk_engine and recommendation_engine had no adapter parameter
at all, so EVERY domain's risks/recommendations were adapter-blind, retail included. 65A closes
that gap by reusing the exact Phase 55 narrative-enrichment machinery already proven safe for
DecisionPackage, applied to Risk and Recommendation:

  * ``risk.business_context`` / ``rec.business_context`` — additive, fully-traced authored-context
    block (new optional field; None when the adapter is unavailable or the metric is unauthored).
  * ``risk.impact`` / ``rec.rationale`` — one authored definitional clause appended (idempotent).

All 54D/55-series guarantees are preserved:
  * No adapter / disabled adapter → byte-identical to pre-65A.
  * Unauthored metric → no-op.
  * Severity/confidence/score/type/evidence/mitigation (risk) and action/type/urgency/impact/
    confidence/score/supporting_* (recommendation) are never changed.
  * Zero unsupported statements. Deterministic.
"""

from __future__ import annotations

import pytest

import enterprise_knowledge as ek
from enterprise_knowledge.context import disabled_adapter, narrative_adapter_for
from narrative_enrichment import enrich_recommendation, enrich_risk
from narrative_enrichment.enrich import _authored_corpus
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


# ── byte-identical when no adapter / disabled ─────────────────────────────────
def test_risk_noop_without_adapter():
    r = _risk()
    before = r.model_copy(deep=True)
    enrich_risk(r, None)
    assert r == before
    assert r.business_context is None


def test_risk_noop_with_disabled_adapter():
    r = _risk()
    before = r.model_copy(deep=True)
    enrich_risk(r, disabled_adapter())
    assert r == before
    assert r.business_context is None


def test_recommendation_noop_without_adapter():
    rec = _rec()
    before = rec.model_copy(deep=True)
    enrich_recommendation(rec, None)
    assert rec == before
    assert rec.business_context is None


def test_recommendation_noop_with_disabled_adapter():
    rec = _rec()
    before = rec.model_copy(deep=True)
    enrich_recommendation(rec, disabled_adapter())
    assert rec == before
    assert rec.business_context is None


# ── enrichment fires for an authored CRM metric ───────────────────────────────
def test_risk_enrichment_block_attached_for_authored_metric():
    r = _risk("customer_retention_rate")
    enrich_risk(r, _enabled_adapter())
    assert r.business_context is not None
    bc = r.business_context
    assert bc["applied"] is True
    assert bc["source"] == "risk_enrichment"
    assert bc["primaryMetric"]["kpiId"] == "customer_retention_rate"


def test_recommendation_enrichment_block_attached_for_authored_metric():
    rec = _rec("customer_retention_rate")
    enrich_recommendation(rec, _enabled_adapter())
    assert rec.business_context is not None
    bc = rec.business_context
    assert bc["applied"] is True
    assert bc["source"] == "recommendation_enrichment"
    assert bc["primaryMetric"]["kpiId"] == "customer_retention_rate"


def test_risk_concept_match_fires_for_column_name():
    r = _risk("customer_churn_rate")
    enrich_risk(r, _enabled_adapter())
    assert r.business_context is not None
    assert r.business_context["primaryMetric"]["kpiId"] == "customer_churn_rate"


def test_recommendation_name_match_fires_friendly_name():
    rec = _rec("Customer Retention")
    enrich_recommendation(rec, _enabled_adapter())
    assert rec.business_context is not None
    assert rec.business_context["primaryMetric"]["name"] == "Customer Retention"


# ── appended clause ────────────────────────────────────────────────────────────
def test_risk_impact_gains_authored_clause():
    base_impact = _risk("customer_retention_rate").impact
    r = _risk("customer_retention_rate")
    enrich_risk(r, _enabled_adapter())
    assert r.impact != base_impact
    assert r.impact.startswith(base_impact)
    assert "In business terms," in r.impact
    assert "Customers kept" in r.impact  # authored meaning for Customer Retention


def test_recommendation_rationale_gains_authored_clause():
    base_rationale = _rec("customer_retention_rate").rationale
    rec = _rec("customer_retention_rate")
    enrich_recommendation(rec, _enabled_adapter())
    assert rec.rationale != base_rationale
    assert rec.rationale.startswith(base_rationale)
    assert "In business terms," in rec.rationale
    assert "Customers kept" in rec.rationale


def test_risk_enrichment_idempotent():
    r = _risk("customer_retention_rate")
    adapter = _enabled_adapter()
    enrich_risk(r, adapter)
    first = r.impact
    enrich_risk(r, adapter)
    assert r.impact == first


def test_recommendation_enrichment_idempotent():
    rec = _rec("customer_retention_rate")
    adapter = _enabled_adapter()
    enrich_recommendation(rec, adapter)
    first = rec.rationale
    enrich_recommendation(rec, adapter)
    assert rec.rationale == first


# ── everything else on the object is untouched ────────────────────────────────
def test_risk_severity_confidence_score_type_unchanged():
    """mitigation is intentionally excluded here — Phase 65B additively enriches it with an
    authored executive-decision clause; see test_narrative_enrichment_65b.py."""
    r = _risk("customer_retention_rate")
    before = (r.severity, r.confidence, r.score, r.type, list(r.evidence))
    enrich_risk(r, _enabled_adapter())
    after = (r.severity, r.confidence, r.score, r.type, list(r.evidence))
    assert after == before


def test_recommendation_action_type_urgency_score_unchanged():
    rec = _rec("customer_retention_rate")
    before = (rec.action, rec.type, rec.urgency, rec.impact, rec.confidence, rec.score,
              list(rec.supporting_drivers), list(rec.supporting_risks), list(rec.supporting_forecasts))
    enrich_recommendation(rec, _enabled_adapter())
    after = (rec.action, rec.type, rec.urgency, rec.impact, rec.confidence, rec.score,
             list(rec.supporting_drivers), list(rec.supporting_risks), list(rec.supporting_forecasts))
    assert after == before


# ── unauthored metric remains a no-op ─────────────────────────────────────────
def test_risk_unauthored_metric_revenue_noop():
    r = _risk("Revenue")
    before = r.model_copy(deep=True)
    enrich_risk(r, _enabled_adapter())
    assert r == before
    assert r.business_context is None


def test_recommendation_unauthored_metric_revenue_noop():
    rec = _rec("Revenue")
    before = rec.model_copy(deep=True)
    enrich_recommendation(rec, _enabled_adapter())
    assert rec == before
    assert rec.business_context is None


# ── zero unsupported statements ───────────────────────────────────────────────
def _assert_added_text_is_authored(added: str, corpus: str) -> None:
    """Phase 65B may append several labeled clauses in one call (meaning / typical cause /
    recommended action); strip the fixed, non-authored connector phrases and require every
    remaining sentence fragment to be verbatim-authored."""
    if not added:
        return
    text = added
    for prefix in ("In business terms,", "Typically driven by", "Recommended action —"):
        text = text.replace(prefix, "")
    pieces = [p.strip().rstrip(".") for p in text.split(". ") if p.strip()]
    assert pieces, f"expected at least one authored fragment in '{added}'"
    for p in pieces:
        assert p in corpus, f"'{p}' not found in authored corpus"


def test_risk_zero_unsupported_statements():
    adapter = _enabled_adapter()
    r = _risk("customer_retention_rate")
    base_impact = _risk("customer_retention_rate").impact
    enrich_risk(r, adapter)
    added = r.impact[len(base_impact):].strip()
    _assert_added_text_is_authored(added, _authored_corpus(adapter))


def test_recommendation_zero_unsupported_statements():
    adapter = _enabled_adapter()
    rec = _rec("customer_churn_rate")
    base_rationale = _rec("customer_churn_rate").rationale
    enrich_recommendation(rec, adapter)
    added = rec.rationale[len(base_rationale):].strip()
    _assert_added_text_is_authored(added, _authored_corpus(adapter))


# ── determinism ────────────────────────────────────────────────────────────────
def test_risk_enrichment_deterministic():
    adapter = _enabled_adapter()
    a = enrich_risk(_risk("customer_retention_rate"), adapter).model_dump()
    b = enrich_risk(_risk("customer_retention_rate"), adapter).model_dump()
    assert a == b


def test_recommendation_enrichment_deterministic():
    adapter = _enabled_adapter()
    a = enrich_recommendation(_rec("customer_retention_rate"), adapter).model_dump()
    b = enrich_recommendation(_rec("customer_retention_rate"), adapter).model_dump()
    assert a == b


# ── engine-level wiring: build_risks / build_recommendations accept adapter ──
def test_build_risks_enriches_when_adapter_supplied():
    from risk_engine import build_risks

    class _Fig:
        forecast_growth = 12.0
        forecast_horizon = 12
        delta_pct = 20.0
        period = "YoY"

    class _Driver:
        metric = "customer_retention_rate"
        driver_type = "concentration"
        direction = "positive"
        contribution_pct = 70.0
        dimension = "Segment"
        dimension_value = "Enterprise"
        confidence = 0.7
        period = "YoY"
        explanation = "Enterprise contributed 70% of customer_retention_rate growth."

    figures = {"customer_retention_rate": _Fig()}
    risks = build_risks(figures=figures, drivers=[_Driver()], forecasts={},
                        lead_metric="customer_retention_rate", adapter=_enabled_adapter())
    assert risks, "expected at least one risk from a 70% concentration driver"
    assert any(r.business_context is not None for r in risks)


def test_build_risks_byte_identical_without_adapter():
    from risk_engine import build_risks

    class _Fig:
        forecast_growth = 12.0
        forecast_horizon = 12
        delta_pct = 20.0
        period = "YoY"

    class _Driver:
        metric = "customer_retention_rate"
        driver_type = "concentration"
        direction = "positive"
        contribution_pct = 70.0
        dimension = "Segment"
        dimension_value = "Enterprise"
        confidence = 0.7
        period = "YoY"
        explanation = "Enterprise contributed 70% of customer_retention_rate growth."

    figures = {"customer_retention_rate": _Fig()}
    kw = dict(figures=figures, drivers=[_Driver()], forecasts={},
              lead_metric="customer_retention_rate")
    a = build_risks(**kw)
    b = build_risks(**kw, adapter=None)
    assert [r.model_dump() for r in a] == [r.model_dump() for r in b]


def test_build_recommendations_enriches_when_adapter_supplied():
    from recommendation_engine import build_recommendations

    class _Fig:
        forecast_growth = 15.0
        forecast_horizon = 12

    class _Driver:
        metric = "customer_retention_rate"
        driver_type = "growth"
        direction = "positive"
        contribution_pct = 55.0
        dimension = "Segment"
        dimension_value = "Enterprise"
        confidence = 0.7
        explanation = "Enterprise contributed 55% of customer_retention_rate growth."

    figures = {"customer_retention_rate": _Fig()}
    recs = build_recommendations(figures=figures, drivers=[_Driver()], risks=[], forecasts={},
                                 lead_metric="customer_retention_rate", adapter=_enabled_adapter())
    assert recs, "expected at least one growth recommendation"
    assert any(r.business_context is not None for r in recs)


def test_build_recommendations_byte_identical_without_adapter():
    from recommendation_engine import build_recommendations

    class _Fig:
        forecast_growth = 15.0
        forecast_horizon = 12

    class _Driver:
        metric = "customer_retention_rate"
        driver_type = "growth"
        direction = "positive"
        contribution_pct = 55.0
        dimension = "Segment"
        dimension_value = "Enterprise"
        confidence = 0.7
        explanation = "Enterprise contributed 55% of customer_retention_rate growth."

    figures = {"customer_retention_rate": _Fig()}
    kw = dict(figures=figures, drivers=[_Driver()], risks=[], forecasts={},
              lead_metric="customer_retention_rate")
    a = build_recommendations(**kw)
    b = build_recommendations(**kw, adapter=None)
    assert [r.model_dump() for r in a] == [r.model_dump() for r in b]
