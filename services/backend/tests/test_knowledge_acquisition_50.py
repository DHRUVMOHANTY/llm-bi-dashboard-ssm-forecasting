"""
Phase 50 — Knowledge Acquisition Engine tests.

Proves the engine turns raw enterprise artifacts into complete, *valid*, deterministic DRAFT
knowledge packs — requiring only business review, no engineering — without ever modifying the EKL,
the parser, or runtime behaviour, and without ever publishing automatically.

Covered: schema analysis, relationship discovery, alias generation, KPI discovery, draft pack
generation, validator compatibility, the approval workflow (validate→approve→publish→serve),
knowledge diff, draft determinism, and enterprise readiness (onboard a new org from artifacts).
"""

from __future__ import annotations

import shutil

import pytest

import enterprise_knowledge as ek
import knowledge_acquisition as ka
from enterprise_knowledge.loader import KnowledgeStore, knowledge_root
from knowledge_acquisition import ingest
from knowledge_acquisition.analyzer import analyze
from knowledge_acquisition.narrative import both_directions, concept_phrase

PIPELINE_DDL = """
CREATE TABLE pipeline_ops (
  reading_id INTEGER PRIMARY KEY,
  terminal_id INTEGER,
  reading_date DATE NOT NULL,
  throughput_volume NUMERIC,
  line_loss NUMERIC,
  tariff_revenue MONEY,
  pump_pressure FLOAT,
  zorp_metric FLOAT,
  FOREIGN KEY (terminal_id) REFERENCES terminals (terminal_id)
);
CREATE TABLE terminals ( terminal_id INTEGER PRIMARY KEY, terminal_name TEXT, region TEXT );
"""

RETAIL_CSV = ("order_id,net_sales,units_sold,region,order_date\n"
              "1,100.50,3,West,2023-01-01\n2,200.00,5,East,2023-02-01\n")


@pytest.fixture()
def live_tree(tmp_path):
    dst = tmp_path / "live"
    shutil.copytree(knowledge_root(), dst)
    return dst


# ── Part 1: ingest + schema analysis ─────────────────────────────────────────
def test_csv_ingest_infers_types():
    raw = ka.from_csv(RETAIL_CSV, "orders")
    cols = {c.name: c for c in raw.tables[0].columns}
    assert cols["net_sales"].data_type == "float"
    assert cols["order_date"].data_type == "date"
    assert cols["order_id"].data_type == "int"


def test_sql_ddl_parses_columns_keys_fks():
    raw = ka.from_sql_ddl(PIPELINE_DDL)
    tbls = {t.name: t for t in raw.tables}
    assert {"pipeline_ops", "terminals"} <= set(tbls)
    assert "reading_id" in tbls["pipeline_ops"].primary_key
    assert ("terminal_id", "terminals", "terminal_id") in tbls["pipeline_ops"].foreign_keys


def test_schema_analyzer_assigns_roles_and_relationships():
    a = analyze(ka.from_sql_ddl(PIPELINE_DDL))
    roles = {c.name: c.role for c in a.columns}
    assert roles["throughput_volume"] == "measure"
    assert roles["reading_date"] == "time"
    assert roles["reading_id"] == "identifier"
    assert roles["terminal_name"] == "dimension"
    assert ("pipeline_ops", "terminals", "terminal_id") in a.structural_relationships


def test_future_ready_adapters_raise_not_implemented():
    assert set(ka.FUTURE_KINDS) == {"power_bi", "tableau", "excel", "pdf"}
    for kind in ka.FUTURE_KINDS:
        with pytest.raises(NotImplementedError):
            ingest.ingest(kind, {})


# ── Part 4 alias + Part 5 narrative ──────────────────────────────────────────
def test_alias_generation_is_deterministic():
    from knowledge_acquisition.aliases import generate_aliases
    a1 = generate_aliases("netSalesAmt")
    a2 = generate_aliases("netSalesAmt")
    assert a1 == a2 and a1 == sorted(a1)
    assert "net sales amount" in a1            # camel split + abbreviation expansion


def test_narrative_drafts_match_business_implication():
    assert concept_phrase("utilization") == "Operational efficiency declined."
    assert concept_phrase("throughput") == "Distribution efficiency deteriorated."
    assert both_directions("inventory")["up"] == "Inventory levels increased."


# ── Parts 2/3/6: draft generation ────────────────────────────────────────────
def test_acquire_produces_draft_with_known_and_unknown_concepts():
    res = ka.acquire("sql_ddl", PIPELINE_DDL, org="hpcl", business_unit="pipeline")
    by_id = {c.id: c for c in res.draft.concepts}
    # EKL-recognised business terms become resolved concepts. Phase 53B-1: pipeline vocabulary is
    # now first-class via the generic/hpcl_pipeline pack, so these resolve to pipeline concepts:
    assert by_id["pipeline_throughput"].resolved and by_id["pipeline_throughput"].concept_role == "throughput"
    assert by_id["pipeline_loss"].resolved and by_id["pipeline_loss"].concept_role == "outcome"     # 'line_loss'
    assert by_id["pressure"].resolved and by_id["pressure"].concept_role == "performance"            # 'pump_pressure'
    # 'tariff_revenue' resolves to inherited revenue (synonym) — not duplicated as an own concept.
    assert "tariff_revenue" not in by_id or by_id["tariff_revenue"].concept_role == "revenue"
    # a genuinely unknown column still stays unresolved with role 'other' (no guessing).
    assert by_id["zorp_metric"].resolved is False and by_id["zorp_metric"].concept_role == "other"


def test_kpi_discovery_only_promotes_known_kpi_roles():
    res = ka.acquire("sql_ddl", PIPELINE_DDL, org="hpcl", business_unit="pipeline")
    kpi_concepts = {k.concept for k in res.draft.kpis}
    assert "pipeline_throughput" in kpi_concepts     # throughput is a KPI role
    assert "zorp_metric" not in kpi_concepts          # unknown → never a KPI


def test_inheritance_discovered_not_duplicated():
    res = ka.acquire("sql_ddl", PIPELINE_DDL, org="hpcl", business_unit="pipeline")
    assert "core/geography" in res.draft.inherits     # region → inherited core concept
    assert "region" not in {c.id for c in res.draft.concepts}   # not duplicated as own


def test_draft_pack_writes_all_nine_files(tmp_path):
    res = ka.acquire("sql_ddl", PIPELINE_DDL, org="hpcl", business_unit="pipeline",
                     root=tmp_path / "staging")
    bu = tmp_path / "staging" / "organizations" / "hpcl" / "pipeline"
    on_disk = {p.name for p in bu.iterdir() if p.suffix == ".json"}
    assert {"_meta.json", "ontology.json", "kpis.json", "dimensions.json", "relationships.json",
            "synonyms.json", "business_rules.json", "narratives.json", "glossary.json"} <= on_disk
    import json
    assert json.loads((bu / "_meta.json").read_text())["status"] == "draft"


# ── Part 7/8: review + approval workflow ─────────────────────────────────────
def test_review_model_explains_every_suggestion():
    res = ka.acquire("sql_ddl", PIPELINE_DDL, org="hpcl", business_unit="pipeline")
    assert res.review.items
    for item in res.review.items:
        assert item.reason and item.decision == "pending"   # every item explained, nothing decided


def test_draft_validates_clean(tmp_path):
    ka.acquire("sql_ddl", PIPELINE_DDL, org="hpcl", business_unit="pipeline", root=tmp_path / "s")
    res = ka.validate_draft(tmp_path / "s", "hpcl", "pipeline")
    assert res.validated and res.errors == []


def test_acquire_alone_never_publishes(tmp_path):
    # writing a draft must NOT make it servable (status=draft); acquire never auto-publishes
    ka.acquire("sql_ddl", PIPELINE_DDL, org="hpcl", business_unit="pipeline", root=tmp_path / "s")
    served = KnowledgeStore(root=tmp_path / "s").load()     # gate=True
    assert not any(p.key == "hpcl/pipeline" for p in served.all_packs())


def test_approval_then_publish_makes_pack_servable(tmp_path, live_tree):
    stg = tmp_path / "s"
    ka.acquire("sql_ddl", PIPELINE_DDL, org="hpcl", business_unit="pipeline", root=stg)
    assert ka.approve(stg, "hpcl", "pipeline").status == "approved"
    pub = ka.publish(stg, "hpcl", "pipeline", live_tree)
    assert pub.published_to
    served = KnowledgeStore(root=live_tree).load()
    assert any(p.key == "hpcl/pipeline" for p in served.all_packs())
    assert served.rejected() == {}


def test_publish_refused_before_approval(tmp_path, live_tree):
    stg = tmp_path / "s"
    ka.acquire("sql_ddl", PIPELINE_DDL, org="hpcl", business_unit="pipeline", root=stg)
    pub = ka.publish(stg, "hpcl", "pipeline", live_tree)   # not approved yet
    assert pub.published_to is None and pub.errors


def test_rejected_decisions_are_kept_in_history(tmp_path):
    stg = tmp_path / "s"
    res = ka.acquire("sql_ddl", PIPELINE_DDL, org="hpcl", business_unit="pipeline", root=stg)
    target = res.draft.concepts[0].id
    review = ka.set_decisions(stg, "hpcl", "pipeline", {target: "rejected"})
    rejected = [i for i in review["items"] if i["decision"] == "rejected"]
    assert rejected and rejected[0]["target"] == target     # kept, not deleted


# ── Part 9: knowledge diff ───────────────────────────────────────────────────
def test_knowledge_diff_reports_changes_against_existing_pack():
    res = ka.acquire("csv", RETAIL_CSV, org="hpcl", business_unit="stores",
                     resolve_org="generic", table_name="orders")
    existing = ek.get_store().get("generic", "retail")
    d = ka.diff_pack(existing, res.draft)
    assert d.has_changes
    assert isinstance(d.added_concepts, list) and isinstance(d.removed_kpis, list)


# ── determinism + enterprise readiness ───────────────────────────────────────
def test_draft_is_byte_deterministic(tmp_path):
    a = ka.acquire("sql_ddl", PIPELINE_DDL, org="hpcl", business_unit="pipeline",
                   root=tmp_path / "a")
    b = ka.acquire("sql_ddl", PIPELINE_DDL, org="hpcl", business_unit="pipeline",
                   root=tmp_path / "b")
    fa = (tmp_path / "a" / "organizations" / "hpcl" / "pipeline" / "ontology.json").read_text()
    fb = (tmp_path / "b" / "organizations" / "hpcl" / "pipeline" / "ontology.json").read_text()
    assert fa == fb
    assert a.draft.to_summary() == b.draft.to_summary()


def test_new_org_onboarded_from_artifacts_only(tmp_path, live_tree):
    # a brand-new organisation, never coded for, produced and published from artifacts alone
    stg = tmp_path / "s"
    ka.acquire("sql_ddl", PIPELINE_DDL, org="bpcl", business_unit="pipeline", root=stg)
    assert ka.validate_draft(stg, "bpcl", "pipeline").validated
    ka.approve(stg, "bpcl", "pipeline")
    ka.publish(stg, "bpcl", "pipeline", live_tree)
    served = KnowledgeStore(root=live_tree).load()
    assert any(p.key == "bpcl/pipeline" for p in served.all_packs())
