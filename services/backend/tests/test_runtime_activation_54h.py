"""
Phase 54H — Runtime Activation & Integration Audit.

Activates the Business Context pipeline in the live Studio orchestrator: one read-only Narrative
Adapter is built **once per session** and the SAME instance is propagated to every wired consumer
(Narrative, Decision, StoryPlan, Dashboard, Memo).

Guarantees proven end-to-end (real SQLite-backed studio runs):
  * flag OFF (default) → the adapter is inert, no surface carries `businessContext` → byte-identical;
  * the adapter is built exactly once per request and cached (same instance propagated);
  * flag ON over a resolvable schema → the adapter is available and only additive `businessContext`
    traceability is attached; the package still builds.
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

import enterprise_knowledge as ek
from data_connectors import ConnectionConfig, SourceKind
from studio_session import apply_message, create_session
import studio_session.orchestrator as orch


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.delenv("EKL_NARRATIVE_ADAPTER", raising=False)
    ek.reset_indexes()
    ek.reload_store()
    yield


@pytest.fixture()
def biz_db(tmp_path):
    """A generic finance-ish schema — does NOT resolve to a confident EKL domain."""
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


@pytest.fixture()
def crm_db(tmp_path):
    """A CRM schema whose columns resolve to the generic/crm pack with confidence."""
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


def _find_business_context(obj) -> list:
    """Every `businessContext` value anywhere in a nested schema dict/list."""
    found = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "businessContext":
                found.append(v)
            found.extend(_find_business_context(v))
    elif isinstance(obj, list):
        for v in obj:
            found.extend(_find_business_context(v))
    return found


def _spy_build_once(monkeypatch):
    """Wrap _build_session_adapter with a call counter (proves 'built exactly once')."""
    calls = {"n": 0}
    original = orch._build_session_adapter

    def _counting(session):
        calls["n"] += 1
        return original(session)

    monkeypatch.setattr(orch, "_build_session_adapter", _counting)
    return calls


# ── flag OFF (default) → byte-identical: no businessContext anywhere ──────────
def test_flag_off_package_has_no_business_context_anywhere(biz_db, monkeypatch):
    calls = _spy_build_once(monkeypatch)
    s = create_session(biz_db)
    apply_message(s, "make the full package on revenue by region")
    assert len(s.artifacts) >= 2
    for art in s.artifacts:
        schema = s.schemas.get(art.id, {})
        assert _find_business_context(schema) == [], f"{art.kind} leaked businessContext with flag off"
    # the adapter was built exactly once for the whole package (dashboard+memo+deck+narrative+…)
    assert calls["n"] == 1


def test_flag_off_adapter_is_inert(biz_db):
    s = create_session(biz_db)
    a = orch._session_adapter(s)
    assert a is not None and a.is_available is False


# ── built once, same instance propagated ─────────────────────────────────────
def test_session_adapter_built_once_and_cached(biz_db):
    s = create_session(biz_db)
    a1 = orch._session_adapter(s)
    a2 = orch._session_adapter(s)
    assert a1 is a2                                    # same instance
    assert s.narrative_adapter is a1                   # cached on the session


def test_generate_reuses_one_adapter_instance(biz_db, monkeypatch):
    calls = _spy_build_once(monkeypatch)
    s = create_session(biz_db)
    apply_message(s, "dashboard on revenue by region")
    apply_message(s, "now a memo")                     # second surface, same session
    # still built once across both turns (schema/domain is stable per session)
    assert calls["n"] == 1


# ── flag ON → adapter resolves from the live schema ──────────────────────────
def test_flag_on_adapter_resolves_domain_from_schema(crm_db, monkeypatch):
    monkeypatch.setenv("EKL_NARRATIVE_ADAPTER", "on")
    s = create_session(crm_db)
    a = orch._session_adapter(s)
    assert a.is_available is True
    dom = a.business_domain()
    assert dom is not None and dom.domain == "crm"
    assert dom.lineage.get("knowledgePack") == "generic/crm"


def test_flag_on_package_propagates_business_context(crm_db, monkeypatch):
    monkeypatch.setenv("EKL_NARRATIVE_ADAPTER", "on")
    calls = _spy_build_once(monkeypatch)
    s = create_session(crm_db)
    apply_message(s, "make the full package")
    # the SAME available adapter reached the builder call sites → dashboard + memo carry it
    dash = next((a for a in s.artifacts if a.kind == "dashboard"), None)
    memo = next((a for a in s.artifacts if a.kind == "memo"), None)
    assert dash is not None
    dash_ctx = _find_business_context(s.schemas[dash.id])
    assert dash_ctx and dash_ctx[0]["source"] == "narrative_adapter"
    assert dash_ctx[0]["domain"]["domain"] == "crm"
    if memo is not None:
        assert _find_business_context(s.schemas[memo.id])
    # built exactly once even though it fed 3 surfaces + narrative/decision/storyplan
    assert calls["n"] == 1
    assert s.narrative_adapter.is_available is True


def test_flag_on_dashboard_is_additive_not_destructive(crm_db, monkeypatch):
    monkeypatch.setenv("EKL_NARRATIVE_ADAPTER", "on")
    s = create_session(crm_db)
    apply_message(s, "dashboard on customer_lifetime_value by region")
    dash = next((a for a in s.artifacts if a.kind == "dashboard"), None)
    schema = s.schemas[dash.id]
    # the standard dashboard structure is intact; businessContext is purely additive
    for key in ("dashboardId", "widgets", "sections", "layouts"):
        assert key in schema
    assert schema["businessContext"]["source"] == "narrative_adapter"
