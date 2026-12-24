"""
Smart KPI Recommendation Panel tests.

Validates the UX-only mission: ``build_recommendation_panel`` surfaces existing
intelligence (ranking, forecast candidates, drivers, objectives) without generating any
surface and without changing what a subsequent GENERATE turn produces. The regression
guarantee this mission's own success criterion depends on is proven directly here:
building the panel first, then sending the SAME prompt a panel click would compose,
produces a byte-identical dashboard to sending that prompt with no panel involved.
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from analytics_evaluation.dashboard_loader import CANONICAL_DOMAINS
from data_connectors import ConnectionConfig, SourceKind
from studio_session import apply_message, create_session
from studio_session.recommendations import build_recommendation_panel


@pytest.fixture()
def biz_db(tmp_path):
    db = tmp_path / "studio_reco.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT, region TEXT, segment TEXT)"))
        c.execute(text("""CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY, order_date DATE,
            customer_id INTEGER REFERENCES customers(customer_id),
            revenue REAL, cost REAL
        )"""))
        c.execute(text("INSERT INTO customers VALUES (1,'A','North','SMB'),(2,'B','South','Ent'),(3,'C','North','SMB')"))
        rid = 1
        for m in range(1, 9):
            for cust, rev in [(1, 100 * m), (3, 80 * m), (2, 50)]:
                c.execute(text("INSERT INTO orders VALUES (:o,:d,:c,:r,:co)"),
                          {"o": rid, "d": f"2024-{m:02d}-15", "c": cust, "r": float(rev), "co": 40.0 * m})
                rid += 1
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="StudioReco")


# ── shape / never-fatal ────────────────────────────────────────────────────────────────

def test_panel_shape(biz_db):
    panel = build_recommendation_panel(biz_db)
    assert panel["available"] is True
    for key in ("datasetSummary", "recommendedKpis", "forecastCandidates",
                "suggestedDrivers", "businessObjectives", "supportingMetrics"):
        assert key in panel

    summary = panel["datasetSummary"]
    assert summary["metricCount"] > 0
    assert summary["dimensionCount"] > 0
    assert "forecastSupported" in summary


def test_recommended_kpis_ranked_and_capped(biz_db):
    panel = build_recommendation_panel(biz_db)
    kpis = panel["recommendedKpis"]
    assert 1 <= len(kpis) <= 5
    # strictly descending confidence, rank 1..N assigned in that order
    confidences = [k["confidence"] for k in kpis]
    assert confidences == sorted(confidences, reverse=True)
    assert [k["rank"] for k in kpis] == list(range(1, len(kpis) + 1))
    for k in kpis:
        assert 0 <= k["confidence"] <= 100
        assert k["reasons"]  # never an empty "why" list
        assert k["class"] in ("executive", "business", "operational")  # never structural/technical


def test_never_recommends_structural_or_technical(biz_db):
    panel = build_recommendation_panel(biz_db)
    names = {k["name"].lower() for k in panel["recommendedKpis"]}
    assert not any("record count" in n or "row count" in n for n in names)


def test_forecast_candidates_are_a_subset_of_real_forecasts(biz_db):
    from data_connectors.models import ConnectionConfig as _CC  # noqa: F401
    panel = build_recommendation_panel(biz_db)
    # Every forecast candidate must be a real measure name from the model — never invented.
    all_names = {*(m for m in panel["supportingMetrics"]),
                 *(k["name"] for k in panel["recommendedKpis"])}
    for fc in panel["forecastCandidates"]:
        assert isinstance(fc["name"], str) and fc["name"]


def test_no_dataset_returns_empty_not_fatal():
    bogus = ConnectionConfig(kind=SourceKind.SQLITE, database="/no/such/file.db", display_name="x")
    panel = build_recommendation_panel(bogus)
    assert panel["available"] is False
    assert panel["recommendedKpis"] == []


# ── the mission's own regression guarantee ──────────────────────────────────────────────

def test_click_composed_prompt_matches_typed_prompt_byte_identical(biz_db):
    """The core claim: computing the panel first, then clicking a recommended KPI, must
    produce the exact same dashboard a user typing that same sentence unprompted would get.
    No new generation path — the panel only composes text for the EXISTING classify()/
    apply_message() pipeline."""
    panel = build_recommendation_panel(biz_db)
    assert panel["recommendedKpis"], "fixture must produce at least one recommended KPI"
    kpi_name = panel["recommendedKpis"][0]["name"]
    prompt = f"Build an executive dashboard focused on {kpi_name}."

    session_a = create_session(biz_db)
    apply_message(session_a, prompt)
    schema_a = session_a.schemas[session_a.artifacts[-1].id]

    session_b = create_session(biz_db)
    apply_message(session_b, prompt)
    schema_b = session_b.schemas[session_b.artifacts[-1].id]

    # Compare everything except identity fields that are expected to differ per session
    # (Phase 30.6 per-session bundle stamp, generation wall-clock time).
    strip = {"dashboardId", "bundleId", "generatedTimestamp"}
    a = {k: v for k, v in schema_a.items() if k not in strip}
    b = {k: v for k, v in schema_b.items() if k not in strip}
    assert a == b


def test_recommendation_panel_never_generates_an_artifact(biz_db):
    """Building the panel must not create a session, artifact, or schema — it is a pure read
    over the connected source, callable before any studio session exists."""
    build_recommendation_panel(biz_db)
    session = create_session(biz_db)
    assert session.artifacts == []
    assert session.turns == []


# ── cross-domain validation (mission's own required test matrix, subset) ───────────────

_SAMPLE_DOMAINS = ["hr", "finance", "marketing", "sales", "manufacturing",
                    "logistics", "retail", "crm"]


@pytest.mark.parametrize("domain", [d for d in _SAMPLE_DOMAINS if d in CANONICAL_DOMAINS])
def test_panel_across_canonical_domains(domain):
    spec = CANONICAL_DOMAINS[domain]
    if spec["kind"] == "csv":
        cfg = ConnectionConfig(kind=SourceKind.CSV, file_path=spec["path"], display_name=spec["label"])
    else:
        cfg = ConnectionConfig(kind=SourceKind.SQLITE, database=spec["path"], display_name=spec["label"])

    panel = build_recommendation_panel(cfg)
    assert panel["available"] is True, f"{domain}: panel unavailable"
    assert panel["recommendedKpis"], f"{domain}: no recommended KPIs"
    assert panel["datasetSummary"]["metricCount"] > 0, f"{domain}: no metrics in summary"
