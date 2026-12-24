"""
Phase 54I — Unified Explainability.

ONE read-only provenance object over a request's Business Context (via the Narrative Adapter). It is
the single source of provenance: every consumer references the same object rather than re-deriving
its own. Inert (byte-identical) when the adapter is unavailable.

Proven here:
  * the object exposes every brief field, is deterministic and fully traceable;
  * inert when the adapter is disabled/None → serialises to {"available": False};
  * end-to-end: flag OFF → no `explainability` block on any surface (byte-identical); flag ON → an
    additive block sourced from the ONE shared object (built once, same instance on the session).
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

import enterprise_knowledge as ek
from data_connectors import ConnectionConfig, SourceKind
from enterprise_knowledge.context import (
    disabled_adapter, narrative_adapter_for,
)
from explainability import Explainability, build_explainability
from studio_session import apply_message, create_session
import studio_session.orchestrator as orch

CRM_COLS = ["customer_churn_rate", "customer_retention_rate", "customer_lifetime_value",
            "net_promoter_score", "sales_win_rate", "lead_conversion", "opportunity"]
CRM_TABLES = ["crm", "opportunities", "cases"]

_FIELDS = {"available", "source", "knowledgePack", "businessUnit", "domain", "resolutionMethod",
           "confidence", "concepts", "kpis", "businessRules", "executiveReasoning",
           "executiveDecisions", "relationships", "businessEvents", "lineageIndex",
           "resolutionTrace", "inheritanceTrace"}


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.delenv("EKL_NARRATIVE_ADAPTER", raising=False)
    ek.reset_indexes()
    ek.reload_store()
    yield


def _enabled_adapter():
    return narrative_adapter_for(CRM_COLS, tables=CRM_TABLES, org="generic", force_enabled=True)


@pytest.fixture()
def crm_db(tmp_path):
    db = tmp_path / "crm.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE accounts (account_id INTEGER PRIMARY KEY, region TEXT, industry TEXT)"))
        c.execute(text("CREATE TABLE deals (deal_id INTEGER PRIMARY KEY, close_date DATE, "
                       "account_id INTEGER REFERENCES accounts(account_id), "
                       "customer_lifetime_value REAL, net_promoter_score REAL, "
                       "sales_win_rate REAL, lead_conversion REAL)"))
        c.execute(text("INSERT INTO accounts VALUES (1,'North','SaaS'),(2,'South','Retail')"))
        for i in range(1, 13):
            c.execute(text("INSERT INTO deals VALUES (:d,:dt,:a,:clv,:nps,:win,:lead)"),
                      {"d": i, "dt": f"2024-{(i % 12) + 1:02d}-15", "a": (i % 2) + 1,
                       "clv": 1000.0 * i, "nps": 30 + i, "win": 0.2 + i * 0.01, "lead": 0.1 + i * 0.01})
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="CRM")


@pytest.fixture()
def biz_db(tmp_path):
    db = tmp_path / "biz.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, region TEXT, segment TEXT)"))
        c.execute(text("CREATE TABLE orders (order_id INTEGER PRIMARY KEY, order_date DATE, "
                       "customer_id INTEGER REFERENCES customers(customer_id), revenue REAL, cost REAL)"))
        c.execute(text("INSERT INTO customers VALUES (1,'North','SMB'),(2,'South','Ent')"))
        for i in range(1, 13):
            c.execute(text("INSERT INTO orders VALUES (:o,:d,:c,:r,:co)"),
                      {"o": i, "d": f"2024-{(i % 12) + 1:02d}-15", "c": (i % 2) + 1,
                       "r": 100.0 * i, "co": 40.0 * i})
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="Biz")


def _find_explainability(obj) -> list:
    found = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "explainability":
                found.append(v)
            found.extend(_find_explainability(v))
    elif isinstance(obj, list):
        for v in obj:
            found.extend(_find_explainability(v))
    return found


# ── inert when the adapter is unavailable ────────────────────────────────────
def test_none_and_disabled_adapter_are_inert():
    for a in (None, disabled_adapter()):
        ex = build_explainability(a)
        assert isinstance(ex, Explainability) and ex.available is False
        assert ex.to_dict() == {"available": False}


def test_low_confidence_adapter_is_inert():
    weak = narrative_adapter_for(["zzz1", "zzz2"], tables=["nothing"], force_enabled=True)
    assert build_explainability(weak).available is False


# ── the object exposes every brief field, from the Business Context ───────────
def test_exposes_all_provenance_fields():
    ex = build_explainability(_enabled_adapter())
    d = ex.to_dict()
    assert set(d) == _FIELDS
    assert d["knowledgePack"] == "generic/crm"
    assert d["businessUnit"] == "crm"
    assert d["domain"] == "crm"
    assert d["resolutionMethod"] and d["confidence"] > 0.0
    assert d["concepts"] and d["kpis"] and d["businessRules"]
    assert d["executiveReasoning"] and d["executiveDecisions"] and d["relationships"]
    assert d["lineageIndex"] and d["resolutionTrace"] and d["inheritanceTrace"]


def test_traceability_is_complete():
    ex = build_explainability(_enabled_adapter()).to_dict()
    for coll in (ex["kpis"], ex["businessRules"], ex["executiveReasoning"],
                 ex["relationships"], ex["executiveDecisions"]):
        assert coll
        for obj in coll:
            assert obj["lineage"]["knowledgePack"] == "generic/crm"
    # every business event carries its source event + lineage
    for e in ex["businessEvents"]:
        assert e["sourceEvent"] and e["lineage"]["knowledgePack"] == "generic/crm"


def test_deterministic():
    a = build_explainability(_enabled_adapter())
    b = build_explainability(_enabled_adapter())
    assert a.to_dict() == b.to_dict()
    assert a.fingerprint() == b.fingerprint()
    assert len(a.fingerprint()) == 64


def test_frozen_immutable():
    import dataclasses
    ex = build_explainability(_enabled_adapter())
    with pytest.raises(dataclasses.FrozenInstanceError):
        ex.available = False                              # type: ignore[misc]


# ── end-to-end: flag OFF → byte-identical (no explainability anywhere) ────────
def test_flag_off_no_explainability_on_any_surface(biz_db):
    s = create_session(biz_db)
    apply_message(s, "make the full package on revenue by region")
    assert len(s.artifacts) >= 2
    for art in s.artifacts:
        assert _find_explainability(s.schemas.get(art.id, {})) == []
    # the session object is inert (built, but not available) — no runtime change
    ex = orch._session_explainability(s)
    assert ex is not None and ex.available is False


# ── end-to-end: flag ON → additive block from ONE shared object ──────────────
def test_flag_on_surfaces_share_one_explainability_object(crm_db, monkeypatch):
    monkeypatch.setenv("EKL_NARRATIVE_ADAPTER", "on")
    s = create_session(crm_db)
    apply_message(s, "make the full package")

    shared = s.explainability
    assert shared is not None and shared.available is True
    assert shared.to_dict()["domain"] == "crm"
    # built once and cached: repeated access returns the SAME object
    assert orch._session_explainability(s) is shared

    stamped = []
    for art in s.artifacts:
        blocks = _find_explainability(s.schemas.get(art.id, {}))
        stamped.extend(b for b in blocks if isinstance(b, dict) and b.get("source") == "unified_explainability")
    assert stamped, "no unified explainability stamped on any surface with the flag on"
    # every stamped block is the serialisation of the ONE shared object (single source of provenance)
    for b in stamped:
        assert b == shared.to_dict()


def test_flag_on_is_additive_not_destructive(crm_db, monkeypatch):
    monkeypatch.setenv("EKL_NARRATIVE_ADAPTER", "on")
    s = create_session(crm_db)
    apply_message(s, "dashboard on customer_lifetime_value by region")
    dash = next((a for a in s.artifacts if a.kind == "dashboard"), None)
    schema = s.schemas[dash.id]
    for key in ("dashboardId", "widgets", "sections", "layouts"):
        assert key in schema
    assert schema["explainability"]["source"] == "unified_explainability"
