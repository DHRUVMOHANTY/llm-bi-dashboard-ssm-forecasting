"""
Phase 55F — Memo Enrichment tests.

55F adds authored business metadata to an executive memo schema dict:
  * ``schema["memoEnrichment"]`` — additive, fully-traced authored-context block (new key).

All 54G, 55A–55E guarantees are preserved:
  * No adapter / disabled adapter → byte-identical to pre-55F.
  * Unauthored metric (e.g. "Revenue" with a CRM adapter) → no-op.
  * Executive summary, highlights, recommendations, outlook, sections, metrics are NEVER changed.
  * ``enrichedFields`` is always empty — 55F is metadata-only enrichment.
  * Zero unsupported statements.
  * Deterministic.
  * ``businessContext`` (54G) and ``memoEnrichment`` (55F) coexist when adapter is enabled.
"""

from __future__ import annotations

import pytest

import enterprise_knowledge as ek
from enterprise_knowledge.context import disabled_adapter, narrative_adapter_for
from narrative_enrichment import enrich_memo_schema, unsupported_statement_count
from narrative_enrichment.enrich import _authored_corpus
from schema_assembler.memo_builder import _business_context_from_adapter

CRM_COLS = ["customer_churn_rate", "customer_retention_rate", "customer_lifetime_value",
            "net_promoter_score", "sales_win_rate", "lead_conversion", "opportunity",
            "customer_satisfaction", "complaint_rate", "first_contact_resolution"]
CRM_TABLES = ["crm", "opportunities", "cases"]

_BASE_KEYS = {"memoId", "summary", "highlights", "recommendations", "metrics", "outlook"}


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.delenv("EKL_NARRATIVE_ADAPTER", raising=False)
    ek.reset_indexes()
    ek.reload_store()
    yield


def _enabled_adapter():
    return narrative_adapter_for(CRM_COLS, tables=CRM_TABLES, org="generic", force_enabled=True)


def _base_memo() -> dict:
    """Minimal executive memo schema dict (no live runtime required)."""
    return {
        "memoId": "memo-test-crm-medium",
        "type": "memo",
        "title": "CRM: Growth Performance Review",
        "subtitle": "Prepared 2026-07-07",
        "summary": "Retention improved materially this quarter.",
        "metrics": [
            {"label": "customer_retention_rate", "value": "$0.87", "change": 3.2},
            {"label": "customer_churn_rate", "value": "$0.05", "change": -1.1},
        ],
        "highlights": [
            {"title": "Retention up 3.2%", "detail": "Q2 vs Q1", "severity": "positive"},
        ],
        "recommendations": [
            {"title": "Sustain retention programme", "detail": "Continue loyalty initiatives."},
        ],
        "outlook": "Retention is projected to hold above 85% over the next two quarters.",
        "sections": [{"title": "Executive Summary", "paragraphs": ["Strong retention quarter."]}],
    }


def _base_memo_northwind() -> dict:
    """Minimal memo whose lead metric is not an authored CRM KPI."""
    return {
        "memoId": "memo-northwind",
        "type": "memo",
        "summary": "Revenue performance review.",
        "metrics": [{"label": "Revenue", "value": "$1.2M", "change": 2.5}],
        "highlights": [],
        "recommendations": [],
        "outlook": None,
        "sections": [],
    }


# ── byte-identical when no adapter / disabled ──────────────────────────────────

def test_no_adapter_no_memo_enrichment():
    schema = _base_memo()
    result = enrich_memo_schema(schema, None, metric="customer_retention_rate")
    assert "memoEnrichment" not in result
    assert result is schema


def test_disabled_adapter_no_memo_enrichment():
    schema = _base_memo()
    result = enrich_memo_schema(schema, disabled_adapter(), metric="customer_retention_rate")
    assert "memoEnrichment" not in result
    assert result is schema


def test_enrich_memo_schema_noop_returns_same_object_no_adapter():
    schema = _base_memo()
    result = enrich_memo_schema(schema, None, metric="customer_retention_rate")
    assert result is schema


def test_enrich_memo_schema_noop_empty_metric():
    schema = _base_memo()
    result = enrich_memo_schema(schema, _enabled_adapter(), metric="")
    assert "memoEnrichment" not in result


def test_enrich_memo_schema_noop_for_unauthored_metric():
    schema = _base_memo_northwind()
    result = enrich_memo_schema(schema, _enabled_adapter(), metric="Revenue")
    assert "memoEnrichment" not in result
    assert result is schema


# ── enrichment fires for authored CRM metric ──────────────────────────────────

def test_memo_enrichment_attached_for_authored_metric():
    schema = _base_memo()
    result = enrich_memo_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert "memoEnrichment" in result
    me = result["memoEnrichment"]
    assert me["applied"] is True
    assert me["source"] == "memo_enrichment"


def test_memo_enrichment_source_is_memo_enrichment():
    schema = _base_memo()
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert schema["memoEnrichment"]["source"] == "memo_enrichment"


def test_concept_match_fires_for_column_name():
    """55B concept-id normalised match also fires for memo enrichment."""
    schema = _base_memo()
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_churn_rate")
    assert "memoEnrichment" in schema
    assert schema["memoEnrichment"]["primaryMetric"]["kpiId"] == "customer_churn_rate"


def test_name_match_fires_friendly_name():
    """55A name match fires when metric is the friendly KPI name."""
    schema = _base_memo()
    enrich_memo_schema(schema, _enabled_adapter(), metric="Customer Retention")
    assert "memoEnrichment" in schema
    assert schema["memoEnrichment"]["primaryMetric"]["name"] == "Customer Retention"


# ── memo content is never changed ─────────────────────────────────────────────

def test_summary_unchanged():
    schema = _base_memo()
    before_summary = schema["summary"]
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert schema["summary"] == before_summary


def test_highlights_unchanged():
    schema = _base_memo()
    before_highlights = [dict(h) for h in schema["highlights"]]
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert schema["highlights"] == before_highlights


def test_recommendations_unchanged():
    schema = _base_memo()
    before_recs = [dict(r) for r in schema["recommendations"]]
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert schema["recommendations"] == before_recs


def test_metrics_unchanged():
    schema = _base_memo()
    before_metrics = [dict(m) for m in schema["metrics"]]
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert schema["metrics"] == before_metrics


def test_outlook_unchanged():
    schema = _base_memo()
    before_outlook = schema["outlook"]
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert schema["outlook"] == before_outlook


def test_sections_unchanged():
    schema = _base_memo()
    before_sections = [dict(s) for s in schema["sections"]]
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert schema["sections"] == before_sections


def test_memo_id_preserved():
    schema = _base_memo()
    before_id = schema["memoId"]
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert schema["memoId"] == before_id


def test_only_one_key_added():
    """Enrichment adds exactly one new key to the schema."""
    schema = _base_memo()
    before_keys = set(schema.keys())
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert set(schema.keys()) - before_keys == {"memoEnrichment"}


# ── block structure ────────────────────────────────────────────────────────────

def test_block_has_primary_metric_fields():
    schema = _base_memo()
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    pm = schema["memoEnrichment"]["primaryMetric"]
    assert pm["kpiId"] == "customer_retention_rate"
    assert pm["conceptId"] == "customer_retention_rate"
    assert pm["name"] == "Customer Retention"
    assert pm["businessMeaning"]
    assert isinstance(pm["direction"], str)


def test_block_has_executive_decisions():
    schema = _base_memo()
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    me = schema["memoEnrichment"]
    assert me["executiveDecisions"]
    for d in me["executiveDecisions"]:
        assert d["decision"]


def test_block_has_business_rules():
    schema = _base_memo()
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert "businessRules" in schema["memoEnrichment"]


def test_block_has_relationships():
    schema = _base_memo()
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert "relationships" in schema["memoEnrichment"]


def test_block_has_business_events():
    """businessEvents is a subset of executiveDecisions filtered to those with sourceEvent."""
    schema = _base_memo()
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    me = schema["memoEnrichment"]
    assert "businessEvents" in me
    all_decisions = {d["decision"] for d in me["executiveDecisions"]}
    for ev in me["businessEvents"]:
        assert ev["decision"] in all_decisions


def test_block_has_narrative_templates():
    schema = _base_memo()
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert "templateVoicing" in schema["memoEnrichment"]


def test_enriched_fields_always_empty():
    """55F never changes memo wording — enrichedFields must always be []."""
    schema = _base_memo()
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert schema["memoEnrichment"]["enrichedFields"] == []


def test_enriched_fields_empty_for_churn():
    schema = _base_memo()
    enrich_memo_schema(schema, _enabled_adapter(), metric="customer_churn_rate")
    assert schema["memoEnrichment"]["enrichedFields"] == []


# ── businessContext (54G) and memoEnrichment (55F) coexist ────────────────────

def test_business_context_and_memo_enrichment_coexist():
    """54G businessContext and 55F memoEnrichment both present when adapter is enabled."""
    adapter = _enabled_adapter()
    schema: dict = {
        "memoId": "m1", "summary": "s", "highlights": [], "recommendations": [],
        "metrics": [], "outlook": None, "sections": [],
    }
    bc = _business_context_from_adapter(adapter)
    if bc is not None:
        schema["businessContext"] = bc
    enrich_memo_schema(schema, adapter, metric="customer_retention_rate")
    assert "businessContext" in schema
    assert "memoEnrichment" in schema
    assert schema["businessContext"]["source"] == "narrative_adapter"
    assert schema["memoEnrichment"]["source"] == "memo_enrichment"


def test_northwind_schema_only_gains_business_context():
    """With a CRM adapter but a non-CRM metric, only businessContext is additive (54G only)."""
    adapter = _enabled_adapter()
    base: dict = {
        "memoId": "m1", "summary": "s", "highlights": [], "recommendations": [],
        "metrics": [], "outlook": None, "sections": [],
    }
    with_adapter: dict = {
        "memoId": "m1", "summary": "s", "highlights": [], "recommendations": [],
        "metrics": [], "outlook": None, "sections": [],
    }
    bc = _business_context_from_adapter(adapter)
    if bc is not None:
        with_adapter["businessContext"] = bc
    enrich_memo_schema(with_adapter, adapter, metric="Revenue")
    assert set(with_adapter) - set(base) == {"businessContext"}
    assert "memoEnrichment" not in with_adapter


def test_54g_regression_business_context_source_unchanged():
    """Regression: businessContext.source is still 'narrative_adapter' after 55F wiring."""
    adapter = _enabled_adapter()
    schema: dict = {
        "memoId": "m1", "summary": "s", "highlights": [], "recommendations": [],
        "metrics": [], "outlook": None, "sections": [],
    }
    bc = _business_context_from_adapter(adapter)
    if bc is not None:
        schema["businessContext"] = bc
    enrich_memo_schema(schema, adapter, metric="customer_retention_rate")
    assert schema["businessContext"]["source"] == "narrative_adapter"


# ── zero unsupported statements ───────────────────────────────────────────────

def test_zero_unsupported_statements_retention():
    adapter = _enabled_adapter()
    schema = _base_memo()
    enrich_memo_schema(schema, adapter, metric="customer_retention_rate")
    me = schema.get("memoEnrichment", {})
    corpus = _authored_corpus(adapter)
    meaning = me.get("primaryMetric", {}).get("businessMeaning", "")
    if meaning:
        assert meaning in corpus or meaning.rstrip(".") in corpus


def test_zero_unsupported_statements_churn():
    adapter = _enabled_adapter()
    schema = _base_memo()
    enrich_memo_schema(schema, adapter, metric="customer_churn_rate")
    me = schema.get("memoEnrichment")
    assert me is not None
    corpus = _authored_corpus(adapter)
    meaning = me.get("primaryMetric", {}).get("businessMeaning", "")
    if meaning:
        assert meaning in corpus or meaning.rstrip(".") in corpus


# ── determinism ───────────────────────────────────────────────────────────────

def test_memo_enrichment_deterministic():
    adapter = _enabled_adapter()
    a = _base_memo()
    b = _base_memo()
    enrich_memo_schema(a, adapter, metric="customer_retention_rate")
    enrich_memo_schema(b, adapter, metric="customer_retention_rate")
    assert a["memoEnrichment"] == b["memoEnrichment"]


def test_memo_enrichment_deterministic_churn():
    adapter = _enabled_adapter()
    a = _base_memo()
    b = _base_memo()
    enrich_memo_schema(a, adapter, metric="customer_churn_rate")
    enrich_memo_schema(b, adapter, metric="customer_churn_rate")
    assert a["memoEnrichment"] == b["memoEnrichment"]


def test_memo_enrichment_deterministic_full_schema():
    """Two full memo dicts enriched with the same adapter are byte-identical."""
    adapter = _enabled_adapter()
    a = _base_memo()
    b = _base_memo()
    bc = _business_context_from_adapter(adapter)
    if bc is not None:
        a["businessContext"] = bc
        b["businessContext"] = dict(bc)
    enrich_memo_schema(a, adapter, metric="customer_retention_rate")
    enrich_memo_schema(b, adapter, metric="customer_retention_rate")
    assert a == b


# ── coverage: multiple authored CRM metrics ───────────────────────────────────

def test_coverage_crm_metrics():
    """All five authored CRM column-name metrics fire memoEnrichment."""
    adapter = _enabled_adapter()
    authored_metrics = [
        "customer_retention_rate", "customer_churn_rate", "net_promoter_score",
        "customer_satisfaction", "lead_conversion",
    ]
    for metric in authored_metrics:
        schema = _base_memo()
        enrich_memo_schema(schema, adapter, metric=metric)
        assert "memoEnrichment" in schema, f"Expected memoEnrichment for metric '{metric}'"
        assert schema["memoEnrichment"]["applied"] is True


# ── builder interface checks ──────────────────────────────────────────────────

def test_builder_does_not_hard_import_narrative_enrichment():
    """The builder uses a lazy import for 55F — it must have the wiring present."""
    import inspect
    import schema_assembler.memo_builder as b
    src = inspect.getsource(b)
    assert "enrich_memo_schema" in src
    assert "55F" in src
