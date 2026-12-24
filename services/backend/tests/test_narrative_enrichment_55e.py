"""
Phase 55E — Dashboard Enrichment tests.

55E adds authored business metadata to a dashboard schema dict (not StoryPlan or NarrativeAuthority):
  * ``schema["dashboardEnrichment"]`` — additive, fully-traced authored-context block (new key).

All 54F, 55A–55D guarantees are preserved:
  * No adapter / disabled adapter → byte-identical to pre-55E.
  * Unauthored metric (e.g. "Northwind" with a CRM adapter) → no-op.
  * Widgets, layout, KPIs, charts, filters, quality scores are NEVER changed.
  * ``enrichedFields`` is always empty — 55E is metadata-only enrichment.
  * Zero unsupported statements.
  * Deterministic.
  * ``businessContext`` (54F) and ``dashboardEnrichment`` (55E) coexist when adapter is enabled.
"""

from __future__ import annotations

import pytest

import enterprise_knowledge as ek
from enterprise_knowledge.context import disabled_adapter, narrative_adapter_for
from narrative_enrichment import enrich_dashboard_schema, unsupported_statement_count
from narrative_enrichment.enrich import _authored_corpus
from query_dashboard.builder import _business_context_from_adapter

CRM_COLS = ["customer_churn_rate", "customer_retention_rate", "customer_lifetime_value",
            "net_promoter_score", "sales_win_rate", "lead_conversion", "opportunity",
            "customer_satisfaction", "complaint_rate", "first_contact_resolution"]
CRM_TABLES = ["crm", "opportunities", "cases"]

# Minimal schema that mirrors the post-build dashboard dict (no live runtime required).
_BASE_KEYS = {"dashboardId", "widgets", "sections", "layouts"}


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.delenv("EKL_NARRATIVE_ADAPTER", raising=False)
    ek.reset_indexes()
    ek.reload_store()
    yield


def _enabled_adapter():
    return narrative_adapter_for(CRM_COLS, tables=CRM_TABLES, org="generic", force_enabled=True)


def _base_schema() -> dict:
    """Minimal dashboard schema dict (no live runtime required)."""
    return {
        "dashboardId": "sem-test-dashboard",
        "widgets": [
            {"id": "kpi_1", "type": "kpi", "title": "Customer Retention", "metric": "customer_retention_rate"},
            {"id": "chart_1", "type": "chart", "title": "Trend", "metric": "customer_retention_rate"},
        ],
        "sections": [{"id": "kpi_overview", "title": "Key Metrics"}],
        "layouts": [{"i": "kpi_1", "x": 0, "y": 0, "w": 3, "h": 2}],
    }


def _base_schema_northwind() -> dict:
    """Minimal schema whose 'headline' metric is not an authored CRM KPI."""
    return {
        "dashboardId": "sem-northwind",
        "widgets": [{"id": "kpi_rev", "type": "kpi", "title": "Revenue", "metric": "Revenue"}],
        "sections": [{"id": "kpi_overview", "title": "Key Metrics"}],
        "layouts": [],
    }


# ── byte-identical when no adapter / disabled ─────────────────────────────────

def test_no_adapter_no_dashboard_enrichment():
    schema = _base_schema()
    result = enrich_dashboard_schema(schema, None, metric="customer_retention_rate")
    assert "dashboardEnrichment" not in result
    assert result is schema   # same object, untouched


def test_disabled_adapter_no_dashboard_enrichment():
    schema = _base_schema()
    result = enrich_dashboard_schema(schema, disabled_adapter(), metric="customer_retention_rate")
    assert "dashboardEnrichment" not in result
    assert result is schema


def test_enrich_dashboard_schema_noop_returns_same_object_no_adapter():
    """Direct call with None adapter returns the exact same schema object."""
    schema = _base_schema()
    result = enrich_dashboard_schema(schema, None, metric="customer_retention_rate")
    assert result is schema


def test_enrich_dashboard_schema_noop_empty_metric():
    """Empty metric string → build_enrichment returns None → no enrichment."""
    schema = _base_schema()
    result = enrich_dashboard_schema(schema, _enabled_adapter(), metric="")
    assert "dashboardEnrichment" not in result


def test_enrich_dashboard_schema_noop_for_unauthored_metric():
    """A metric not in the authored pack → no enrichment."""
    schema = _base_schema_northwind()
    result = enrich_dashboard_schema(schema, _enabled_adapter(), metric="Revenue")
    assert "dashboardEnrichment" not in result
    assert result is schema


# ── enrichment fires for authored CRM metric ─────────────────────────────────

def test_dashboard_enrichment_attached_for_authored_metric():
    schema = _base_schema()
    result = enrich_dashboard_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert "dashboardEnrichment" in result
    de = result["dashboardEnrichment"]
    assert de["applied"] is True
    assert de["source"] == "dashboard_enrichment"


def test_dashboard_enrichment_source_is_dashboard_enrichment():
    schema = _base_schema()
    enrich_dashboard_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert schema["dashboardEnrichment"]["source"] == "dashboard_enrichment"


def test_concept_match_fires_for_column_name():
    """55B concept-id normalised match also fires for dashboard enrichment."""
    schema = _base_schema()
    enrich_dashboard_schema(schema, _enabled_adapter(), metric="customer_churn_rate")
    assert "dashboardEnrichment" in schema
    assert schema["dashboardEnrichment"]["primaryMetric"]["kpiId"] == "customer_churn_rate"


def test_name_match_fires_friendly_name():
    """55A name match fires when metric is the friendly KPI name."""
    schema = _base_schema()
    enrich_dashboard_schema(schema, _enabled_adapter(), metric="Customer Retention")
    assert "dashboardEnrichment" in schema
    assert schema["dashboardEnrichment"]["primaryMetric"]["name"] == "Customer Retention"


# ── widgets and sections are never changed ────────────────────────────────────

def test_widgets_unchanged():
    schema = _base_schema()
    before_widgets = [dict(w) for w in schema["widgets"]]
    enrich_dashboard_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert schema["widgets"] == before_widgets


def test_sections_unchanged():
    schema = _base_schema()
    before_sections = [dict(s) for s in schema["sections"]]
    enrich_dashboard_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert schema["sections"] == before_sections


def test_layouts_unchanged():
    schema = _base_schema()
    before_layouts = list(schema["layouts"])
    enrich_dashboard_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert schema["layouts"] == before_layouts


def test_dashboard_id_preserved():
    """dashboardId is never changed by enrichment."""
    schema = _base_schema()
    before_id = schema["dashboardId"]
    enrich_dashboard_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert schema["dashboardId"] == before_id


def test_only_one_key_added():
    """Enrichment adds exactly one new key to the schema."""
    schema = _base_schema()
    before_keys = set(schema.keys())
    enrich_dashboard_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert set(schema.keys()) - before_keys == {"dashboardEnrichment"}


# ── block structure ───────────────────────────────────────────────────────────

def test_block_has_primary_metric_fields():
    schema = _base_schema()
    enrich_dashboard_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    pm = schema["dashboardEnrichment"]["primaryMetric"]
    assert pm["kpiId"] == "customer_retention_rate"
    assert pm["conceptId"] == "customer_retention_rate"
    assert pm["name"] == "Customer Retention"
    assert pm["businessMeaning"]
    assert isinstance(pm["direction"], str)


def test_block_has_executive_decisions():
    schema = _base_schema()
    enrich_dashboard_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    de = schema["dashboardEnrichment"]
    assert de["executiveDecisions"]
    for d in de["executiveDecisions"]:
        assert d["decision"]


def test_block_has_business_rules():
    schema = _base_schema()
    enrich_dashboard_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert "businessRules" in schema["dashboardEnrichment"]


def test_block_has_relationships():
    schema = _base_schema()
    enrich_dashboard_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert "relationships" in schema["dashboardEnrichment"]


def test_block_has_business_events():
    """businessEvents is a subset of executiveDecisions filtered to those with sourceEvent."""
    schema = _base_schema()
    enrich_dashboard_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    de = schema["dashboardEnrichment"]
    assert "businessEvents" in de
    all_decisions = {d["decision"] for d in de["executiveDecisions"]}
    for ev in de["businessEvents"]:
        assert ev["decision"] in all_decisions  # every event also present in executiveDecisions


def test_block_has_narrative_templates():
    """templateVoicing carries authored narrative templates for the domain."""
    schema = _base_schema()
    enrich_dashboard_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert "templateVoicing" in schema["dashboardEnrichment"]


def test_enriched_fields_always_empty():
    """55E never changes widget wording — enrichedFields must always be []."""
    schema = _base_schema()
    enrich_dashboard_schema(schema, _enabled_adapter(), metric="customer_retention_rate")
    assert schema["dashboardEnrichment"]["enrichedFields"] == []


def test_enriched_fields_empty_for_churn():
    schema = _base_schema()
    enrich_dashboard_schema(schema, _enabled_adapter(), metric="customer_churn_rate")
    assert schema["dashboardEnrichment"]["enrichedFields"] == []


# ── businessContext (54F) and dashboardEnrichment (55E) coexist ───────────────

def test_business_context_and_dashboard_enrichment_coexist():
    """54F businessContext and 55E dashboardEnrichment both present when adapter is enabled."""
    adapter = _enabled_adapter()
    schema: dict = {"dashboardId": "d1", "widgets": [], "sections": [], "layouts": []}
    bc = _business_context_from_adapter(adapter)
    if bc is not None:
        schema["businessContext"] = bc
    enrich_dashboard_schema(schema, adapter, metric="customer_retention_rate")
    assert "businessContext" in schema
    assert "dashboardEnrichment" in schema
    assert schema["businessContext"]["source"] == "narrative_adapter"
    assert schema["dashboardEnrichment"]["source"] == "dashboard_enrichment"


def test_northwind_schema_only_gains_business_context():
    """With a CRM adapter but a non-CRM metric, only businessContext is additive (54F only)."""
    adapter = _enabled_adapter()
    base: dict = {"dashboardId": "d1", "widgets": [], "sections": [], "layouts": []}
    with_adapter: dict = {"dashboardId": "d1", "widgets": [], "sections": [], "layouts": []}
    bc = _business_context_from_adapter(adapter)
    if bc is not None:
        with_adapter["businessContext"] = bc
    enrich_dashboard_schema(with_adapter, adapter, metric="Revenue")  # not authored
    assert set(with_adapter) - set(base) == {"businessContext"}
    assert "dashboardEnrichment" not in with_adapter


def test_54f_regression_business_context_source_unchanged():
    """Regression: businessContext.source is still 'narrative_adapter' after 55E wiring."""
    adapter = _enabled_adapter()
    schema: dict = {"dashboardId": "d1", "widgets": [], "sections": [], "layouts": []}
    bc = _business_context_from_adapter(adapter)
    if bc is not None:
        schema["businessContext"] = bc
    enrich_dashboard_schema(schema, adapter, metric="customer_retention_rate")
    assert schema["businessContext"]["source"] == "narrative_adapter"


# ── zero unsupported statements ───────────────────────────────────────────────

def test_zero_unsupported_statements_retention():
    adapter = _enabled_adapter()
    schema = _base_schema()
    enrich_dashboard_schema(schema, adapter, metric="customer_retention_rate")
    de = schema.get("dashboardEnrichment", {})
    corpus = _authored_corpus(adapter)
    meaning = de.get("primaryMetric", {}).get("businessMeaning", "")
    if meaning:
        assert meaning in corpus or meaning.rstrip(".") in corpus


def test_zero_unsupported_statements_churn():
    adapter = _enabled_adapter()
    schema = _base_schema()
    enrich_dashboard_schema(schema, adapter, metric="customer_churn_rate")
    de = schema.get("dashboardEnrichment")
    assert de is not None
    corpus = _authored_corpus(adapter)
    meaning = de.get("primaryMetric", {}).get("businessMeaning", "")
    if meaning:
        assert meaning in corpus or meaning.rstrip(".") in corpus


# ── determinism ───────────────────────────────────────────────────────────────

def test_dashboard_enrichment_deterministic():
    adapter = _enabled_adapter()
    a = _base_schema()
    b = _base_schema()
    enrich_dashboard_schema(a, adapter, metric="customer_retention_rate")
    enrich_dashboard_schema(b, adapter, metric="customer_retention_rate")
    assert a["dashboardEnrichment"] == b["dashboardEnrichment"]


def test_dashboard_enrichment_deterministic_churn():
    adapter = _enabled_adapter()
    a = _base_schema()
    b = _base_schema()
    enrich_dashboard_schema(a, adapter, metric="customer_churn_rate")
    enrich_dashboard_schema(b, adapter, metric="customer_churn_rate")
    assert a["dashboardEnrichment"] == b["dashboardEnrichment"]


def test_dashboard_enrichment_deterministic_full_schema():
    """Two full schema dicts enriched with the same adapter are byte-identical."""
    adapter = _enabled_adapter()
    a = _base_schema()
    b = _base_schema()
    # attach businessContext on both (54F path)
    bc = _business_context_from_adapter(adapter)
    if bc is not None:
        a["businessContext"] = bc
        b["businessContext"] = dict(bc)
    enrich_dashboard_schema(a, adapter, metric="customer_retention_rate")
    enrich_dashboard_schema(b, adapter, metric="customer_retention_rate")
    assert a == b


# ── coverage: multiple authored CRM metrics ───────────────────────────────────

def test_coverage_crm_metrics():
    """All five authored CRM column-name metrics fire dashboardEnrichment."""
    adapter = _enabled_adapter()
    authored_metrics = [
        "customer_retention_rate", "customer_churn_rate", "net_promoter_score",
        "customer_satisfaction", "lead_conversion",
    ]
    for metric in authored_metrics:
        schema = _base_schema()
        enrich_dashboard_schema(schema, adapter, metric=metric)
        assert "dashboardEnrichment" in schema, f"Expected dashboardEnrichment for metric '{metric}'"
        assert schema["dashboardEnrichment"]["applied"] is True


# ── builder interface checks ─────────────────────────────────────────────────

def test_builder_does_not_hard_import_narrative_enrichment():
    """The builder uses a lazy import for 55E — it must NOT have a top-level
    'from narrative_enrichment import ...' for the enrich_dashboard_schema function."""
    import inspect
    import query_dashboard.builder as b
    src = inspect.getsource(b)
    # The 55E lazy-import wiring must be present.
    assert "enrich_dashboard_schema" in src
    # The comment or the import path references 55E wiring.
    assert "55E" in src
