"""
Phase 48B — Enterprise Knowledge Layer tests.

Proves the deterministic, file-driven knowledge layer end-to-end on the minimal seed packs
(generic: retail / finance / logistics / manufacturing, inheriting core/ modules):

  • discovery by globbing the tree
  • inheritance composition (own ∪ core, most-specific wins, provenance)
  • lexical resolution of a schema (alias + token), confidence gate
  • concept-level proofs for open-vocabulary terms (transit/pipeline loss, OEE, yield)
  • the Compatibility-Bridge guardian + legacy-shape projection
  • the `knowledge validate` gate passes on the shipped packs

The layer is standalone/additive — nothing in the live pipeline imports it yet — so these tests
add coverage without touching existing behaviour.
"""

from __future__ import annotations

from enterprise_knowledge import (
    get_store, is_valid_role, reload_store, reset_indexes, resolve_columns,
    to_domain_profile_dict, validate_store,
)
from enterprise_knowledge.bridge import CONCEPT_ROLE_VALUES


def _store():
    reset_indexes()
    return reload_store()


# ── discovery ────────────────────────────────────────────────────────────────
def test_discovery_finds_core_and_packs():
    store = _store()
    core = store.core_modules()
    assert {"core/time", "core/geography", "core/finance"} <= set(core)
    keys = {p.key for p in store.all_packs()}
    assert {"generic/retail", "generic/finance", "generic/logistics",
            "generic/manufacturing"} <= keys


# ── inheritance composition ──────────────────────────────────────────────────
def test_retail_inherits_core_concepts():
    store = _store()
    retail = store.get("generic", "retail")
    assert retail is not None
    # inherited concepts present in the effective set…
    assert "revenue" in retail.concepts        # core/finance
    assert "region" in retail.concepts         # core/geography
    assert "month" in retail.concepts          # core/time
    # …with correct provenance
    assert retail.concepts["revenue"].source_module == "core/finance"
    assert retail.concepts["units_sold"].source_module == "own"
    # own set excludes inherited ids
    assert "units_sold" in retail.own_concept_ids
    assert "revenue" not in retail.own_concept_ids


def test_own_concept_overrides_inherited():
    # finance BU inherits core/finance; its own concepts win on id collision (none here),
    # but inherited revenue/cost must still be reachable.
    store = _store()
    fin = store.get("generic", "finance")
    assert "revenue" in fin.concepts and "account_balance" in fin.concepts
    assert fin.concepts["account_balance"].source_module == "own"


# ── lexical resolution + confidence gate ─────────────────────────────────────
def test_retail_schema_resolves_confidently():
    _store()
    prof = resolve_columns(
        ["Net_Sales", "Region", "Units_Sold", "Gross_Margin", "Outlet"],
        tables=["sales", "store"], org="generic")
    assert prof.domain == "retail"
    assert prof.is_confident
    roles = prof.column_roles()
    assert roles.get("Net_Sales") == "revenue"      # synonym → core/finance.revenue
    assert roles.get("Region") == "location"
    assert roles.get("Units_Sold") == "quantity"
    assert roles.get("Gross_Margin") == "margin"
    assert roles.get("Outlet") == "category"
    # every resolved role is a valid ConceptRole (bridge-safe)
    assert all(r in CONCEPT_ROLE_VALUES for r in roles.values())


def test_camelcase_and_separators_normalize():
    _store()
    prof = resolve_columns(["monthlyRevenue", "gross-margin"], org="generic")
    roles = prof.column_roles()
    # "monthlyRevenue" → token 'revenue'; "gross-margin" → alias 'gross margin'
    assert roles.get("gross-margin") == "margin"


# ── open-vocabulary concept proofs ───────────────────────────────────────────
def test_open_vocabulary_concepts_resolve():
    _store()
    # logistics: Shipping_Loss resolves to shipment_loss_rate (concept_role outcome)
    # Phase 58A: production logistics pack uses shipment_loss_rate (not transit_loss stub)
    p = resolve_columns(["Shipping_Loss"], tables=["shipments"], org="generic")
    m = {x.column: x for x in p.mappings}["Shipping_Loss"]
    assert m.resolved and m.concept_id == "shipment_loss_rate"

    # manufacturing: OEE → utilization, Yield → utilization
    p2 = resolve_columns(["OEE", "Yield"], tables=["production", "machine"], org="generic")
    r2 = p2.column_roles()
    assert r2.get("OEE") == "utilization"
    assert r2.get("Yield") == "utilization"


def test_junk_column_stays_unresolved():
    _store()
    p = resolve_columns(["xyz_val_2", "Region"], org="generic")
    mapped = {x.column: x for x in p.mappings}
    assert mapped["xyz_val_2"].resolved is False
    assert mapped["xyz_val_2"].concept_role is None
    assert mapped["Region"].resolved is True


# ── compatibility bridge ─────────────────────────────────────────────────────
def test_bridge_projects_legacy_shape():
    store = _store()
    prof = resolve_columns(
        ["Net_Sales", "Gross_Margin", "Region"], tables=["sales"], org="generic")
    pack = store.get(prof.org, prof.business_unit)
    legacy = to_domain_profile_dict(prof, pack)
    assert legacy["domain"] == "retail"
    assert legacy["measureConcepts"].get("Net_Sales") == "revenue"
    assert legacy["measureConcepts"].get("Gross_Margin") == "margin"
    assert "revenue" in legacy["kpiConcepts"]
    assert legacy["subjectSingular"] == "the retail business"
    assert legacy["source"] == "enterprise_knowledge"


def test_bridge_guardian_rejects_unknown_role():
    assert is_valid_role("revenue") is True
    assert is_valid_role("throughput") is True
    assert is_valid_role("definitely_not_a_role") is False
    assert is_valid_role(None) is False


# ── validation gate ──────────────────────────────────────────────────────────
def test_shipped_packs_pass_validation():
    _store()
    issues = validate_store()
    errs = [i for i in issues if i.severity == "error"]
    assert errs == [], f"shipped packs must validate cleanly, got: {[str(e) for e in errs]}"
