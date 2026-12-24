"""
Phase 48D — Enterprise Knowledge **authoring framework** tests.

Proves the EKL is knowledge-driven, not code-driven: a new business domain is added by authoring
a pack, with no backend code changes. The full lifecycle is exercised end-to-end —

    scaffold ─▶ author ─▶ validate ─▶ approve ─▶ discover ─▶ register ─▶ resolve

and the complete production-quality **generic/retail** reference pack (all 9 files) is verified as
the worked example, including its path through the live Semantic Parser enrichment.

Nothing here modifies existing business logic; golden-dataset preservation is proven by the full
regression suite continuing to pass (these tests target the authoring/validation surface).
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

import pytest

import enterprise_knowledge as ek
from enterprise_knowledge.checks import errors, has_errors, validate_pack
from enterprise_knowledge.index import ConceptIndex
from enterprise_knowledge.loader import KnowledgeStore, knowledge_root
from enterprise_knowledge.models import SchemaColumn, SchemaInput

REF_FILES = {
    "_meta.json", "ontology.json", "kpis.json", "dimensions.json", "relationships.json",
    "synonyms.json", "business_rules.json", "narratives.json", "glossary.json",
}


@pytest.fixture()
def tree(tmp_path) -> Path:
    """A realistic, self-contained copy of the shipped knowledge tree (core modules included),
    so authoring/inheritance behaves exactly as it does in production."""
    dst = tmp_path / "knowledge"
    shutil.copytree(knowledge_root(), dst)
    return dst


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def _approve(bu_dir: Path) -> None:
    meta = bu_dir / "_meta.json"
    d = json.loads(meta.read_text())
    d["status"] = "approved"
    meta.write_text(json.dumps(d))


# ── the pack contract ────────────────────────────────────────────────────────
def test_pack_contract_lists_nine_files():
    structure = ek.pack_structure()
    assert REF_FILES <= set(structure)
    assert structure["ontology.json"]["required"] and structure["_meta.json"]["required"]
    # companion files are optional (a pack with only ontology+meta is still valid)
    assert structure["kpis.json"]["required"] is False


# ── the reference pack (generic/retail) ──────────────────────────────────────
def test_reference_pack_is_complete():
    bu_dir = knowledge_root() / "organizations" / "generic" / "retail"
    on_disk = {p.name for p in bu_dir.iterdir() if p.suffix == ".json"}
    assert REF_FILES <= on_disk, f"reference pack missing files: {REF_FILES - on_disk}"

    pack = ek.get_store().get("generic", "retail")
    assert all(pack.file_sections.values()), pack.file_sections
    assert pack.kpis and pack.dimensions and pack.relationships
    assert pack.business_rules and pack.glossary
    # every kpi references a real concept and declares a direction
    cids = set(pack.concepts)
    for kpi in pack.kpis:
        assert kpi["concept"] in cids
        assert kpi["direction"] in {"higher_is_better", "lower_is_better", "neutral"}


def test_reference_pack_validates_clean():
    pack = ek.get_store().get("generic", "retail")
    issues = validate_pack(pack, set(ek.get_store().core_modules()))
    assert errors(issues) == [], [str(i) for i in errors(issues)]


def test_shipped_tree_has_zero_errors():
    issues = ek.validate_path()                       # full tree, gate=False
    assert errors(issues) == [], [str(i) for i in errors(issues)]


def test_all_expected_packs_registered_none_rejected():
    store = ek.reload_store()
    keys = {p.key for p in store.all_packs()}
    assert {"generic/retail", "generic/finance", "generic/logistics",
            "generic/manufacturing", "generic/saas"} <= keys
    assert store.rejected() == {}                     # nothing the gate had to refuse


# ── inheritance engine: core → generic retail ────────────────────────────────
def test_inheritance_chain_flattened_with_provenance():
    retail = ek.get_store().get("generic", "retail")
    # inherited from the three core modules…
    assert retail.concepts["revenue"].source_module == "core/finance"
    assert retail.concepts["region"].source_module == "core/geography"
    assert retail.concepts["month"].source_module == "core/time"
    # own business concepts carry source "own" and are in the own set…
    assert retail.concepts["sell_through"].source_module == "own"
    assert {"footfall", "sell_through", "inventory_on_hand"} <= retail.own_concept_ids
    # …and inherited ids are NOT counted as own
    assert "revenue" not in retail.own_concept_ids


# ── semantic resolution through the reference pack ───────────────────────────
def test_reference_pack_resolves_retail_schema():
    ek.reset_indexes(); ek.reload_store()
    prof = ek.resolve_columns(
        ["Net_Sales", "Units_Sold", "Gross_Margin", "Footfall", "Sell_Through",
         "On_Hand", "Region", "Outlet"],
        tables=["sales", "store"], org="generic")
    assert prof.domain == "retail" and prof.is_confident
    roles = prof.column_roles()
    assert roles["Net_Sales"] == "revenue"
    assert roles["Units_Sold"] == "quantity"
    assert roles["Gross_Margin"] == "margin"
    assert roles["Footfall"] == "throughput"          # own concept added in 48D
    assert roles["Sell_Through"] == "utilization"
    assert roles["On_Hand"] == "inventory"
    # every resolved role is bridge-safe
    assert all(ek.is_valid_role(r) for r in roles.values())


# ── authoring framework: scaffold → validate ─────────────────────────────────
def test_scaffold_writes_complete_valid_pack(tree):
    bu_dir = ek.scaffold_pack(tree, "generic", "energy", "energy")
    on_disk = {p.name for p in bu_dir.iterdir() if p.suffix == ".json"}
    assert REF_FILES <= on_disk
    # the skeleton validates with zero errors immediately (it inherits real core modules)
    assert not has_errors(ek.validate_path(tree))


# ── discovery + registration: drop a folder, no code ─────────────────────────
def test_drop_folder_is_discovered_and_registered(tree):
    ek.scaffold_pack(tree, "generic", "telco", "telecom")
    _approve(tree / "organizations" / "generic" / "telco")
    store = KnowledgeStore(root=tree).load()           # runtime store, gate=True
    assert any(p.key == "generic/telco" for p in store.all_packs())
    # resolvable end-to-end with no code registration anywhere
    prof = ek.resolve_with_store(
        SchemaInput(columns=[SchemaColumn(name="example_value", role="measure")],
                    tables=["telecom"], org="generic"),
        store)
    assert "example_value" in {m.column for m in prof.mappings}


def test_draft_pack_not_served_until_approved(tree):
    ek.scaffold_pack(tree, "generic", "pharma", "pharma")   # scaffold → status draft
    served = KnowledgeStore(root=tree).load()
    assert not any(p.key == "generic/pharma" for p in served.all_packs())
    _approve(tree / "organizations" / "generic" / "pharma")
    served2 = KnowledgeStore(root=tree).load()
    assert any(p.key == "generic/pharma" for p in served2.all_packs())


# ── "no runtime loading of invalid packs" ────────────────────────────────────
def test_invalid_pack_is_rejected_and_never_served(tree):
    bad = tree / "organizations" / "generic" / "broken"
    _write(bad / "ontology.json", {
        "domain": "broken",
        "concepts": [{"id": "x", "name": "X", "meaning": "m", "concept_role": "NOT_A_ROLE"}]})
    _write(bad / "_meta.json", {"pack_id": "generic/broken", "version": "0.1.0",
                                "compatibility_version": "ekl-1", "status": "approved"})
    store = KnowledgeStore(root=tree).load()           # gate=True
    assert not any(p.key == "generic/broken" for p in store.all_packs())
    assert store.rejected().get("generic/broken", 0) >= 1


# ── validator: specific failure modes the brief calls out ────────────────────
def test_duplicate_alias_detected(tree):
    bu = tree / "organizations" / "generic" / "dupalias"
    _write(bu / "ontology.json", {"domain": "dupalias", "concepts": [
        {"id": "a", "name": "Alpha", "aliases": ["shared"], "meaning": "m",
         "concept_role": "revenue"},
        {"id": "b", "name": "Beta", "aliases": ["shared"], "meaning": "m",
         "concept_role": "cost"}]})
    issues = ek.validate_path(tree)
    msgs = [i.message for i in issues if i.pack == "generic/dupalias" and i.severity == "error"]
    assert any("duplicate alias" in m for m in msgs), msgs


def test_broken_reference_and_missing_direction_detected(tree):
    bu = tree / "organizations" / "generic" / "brokenref"
    _write(bu / "ontology.json", {"domain": "brokenref", "concepts": [
        {"id": "sales", "name": "Sales", "meaning": "m", "concept_role": "revenue"}]})
    _write(bu / "kpis.json", {"domain": "brokenref", "kpis": [
        {"id": "k1", "concept": "ghost_concept", "direction": "higher_is_better"},  # bad ref
        {"id": "k2", "concept": "sales"}]})                                          # missing dir
    _write(bu / "relationships.json", {"domain": "brokenref", "relationships": [
        {"from": "sales", "to": "ghost_concept", "type": "drives"}]})               # bad ref
    errs = [i.message for i in ek.validate_path(tree)
            if i.pack == "generic/brokenref" and i.severity == "error"]
    assert any("unknown concept 'ghost_concept'" in m for m in errs)
    assert any("missing 'direction'" in m for m in errs)


def test_circular_relationship_detected(tree):
    bu = tree / "organizations" / "generic" / "cyclic"
    _write(bu / "ontology.json", {"domain": "cyclic", "concepts": [
        {"id": "a", "name": "A", "meaning": "m", "concept_role": "revenue"},
        {"id": "b", "name": "B", "meaning": "m", "concept_role": "cost"}]})
    _write(bu / "relationships.json", {"domain": "cyclic", "relationships": [
        {"from": "a", "to": "b", "type": "drives"},
        {"from": "b", "to": "a", "type": "drives"}]})
    warns = [i.message for i in ek.validate_path(tree)
             if i.pack == "generic/cyclic" and i.severity == "warning"]
    assert any("circular reference" in m for m in warns), warns


# ── embedding generation seam (deterministic, no model dependency) ───────────
class _HashingProvider:
    """A tiny deterministic bag-of-tokens embedder — proves the embedding-generation seam works
    end-to-end WITHOUT pulling in sentence-transformers/FAISS (which remain out of scope)."""
    dim = 64

    @property
    def available(self) -> bool:
        return True

    @property
    def model_id(self) -> str:
        return "hashing-test"

    def embed(self, texts):
        import numpy as np
        out = np.zeros((len(texts), self.dim), dtype="float32")
        for i, t in enumerate(texts):
            for tok in re.findall(r"[a-z0-9]+", t.lower()):
                h = int(hashlib.md5(tok.encode()).hexdigest(), 16) % self.dim
                out[i, h] += 1.0
        return out


def test_embedding_generation_seam_builds_vectors_and_matches():
    saas = ek.get_store().get("generic", "saas")
    index = ConceptIndex(saas, provider=_HashingProvider())
    # Phase 53: alias-level embeddings — one vector PER SURFACE FORM (name + each alias), so the
    # matrix has at least as many rows as concepts and retrieval max-pools them per concept.
    assert index._vectors is not None
    assert index._vectors.shape[0] >= len(saas.concepts)
    assert len(index._owner) == index._vectors.shape[0]
    # a semantically-near, lexically-non-exact column still finds a concept via cosine
    hit = index.match_embedding("monthly recurring income")
    assert hit is not None and hit[1] > 0.0


# ── end-to-end: Unknown Schema → Knowledge Pack → Semantic Parser ────────────
def test_end_to_end_through_semantic_parser(monkeypatch):
    """The reference pack reaches the LIVE enrichment: a retail schema with genuinely
    unfamiliar columns (footfall, sell-through) — which the legacy annotator leaves OTHER — is
    filled by the knowledge pack, with traceability, through the unmodified parser seam."""
    monkeypatch.setenv("EKL_INTEGRATION", "on")
    from semantic_enrichment import enrich_model
    from semantic_enrichment.models import ConceptRole
    from semantic_model.models import (
        Dimension, Entity, FieldRef, Measure, MetricType, SemanticModel, TimeDimension)

    def _m(name, col, fmt="number"):
        return Measure(name=name, ref=FieldRef(entity="sales", table="sales", column=col),
                       aggregation="SUM", metric_type=MetricType.ADDITIVE, format_hint=fmt)

    sales = Entity(
        name="Sale", table="sales", role="fact", grain="one per line",
        measures=[_m("Net Sales", "net_sales", fmt="currency"),
                  _m("Footfall", "footfall"),            # legacy → OTHER, EKL → throughput
                  _m("Sell Through", "sell_through")],   # legacy → OTHER, EKL → utilization
        dimensions=[Dimension(name="Outlet",
                              ref=FieldRef(entity="sales", table="sales", column="outlet"),
                              kind="categorical", cardinality=12)],
        time_dimension=TimeDimension(
            name="Date", ref=FieldRef(entity="sales", table="sales", column="sale_date")),
        row_count=4000)
    model = SemanticModel(name="RetailStore", entities=[sales])

    profile = enrich_model(model)
    by_col = {a.column: a for a in profile.annotations}
    assert by_col["footfall"].concept is ConceptRole.THROUGHPUT
    assert by_col["sell_through"].concept is ConceptRole.UTILIZATION
    assert "ekl:" in by_col["footfall"].evidence          # traceability to the pack
    # a profile valid for every downstream consumer (the bridge held)
    assert profile.to_dict()["domain"]
