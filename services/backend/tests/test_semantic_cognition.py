"""
Semantic cognition adapter tests (Phase 20.5, slice 1).

Proves the unified findings path: cross-entity reasoning (Revenue by Region, which
spans orders→customers) and the metric-aware rule — additive measures yield a
concentration/leader finding, ratios yield a SPREAD finding (never a total). Findings
feed select_archetype unchanged.
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind
from schema_assembler.narrative_planner import select_archetype
from semantic_cognition_adapter import derive_findings
from semantic_cognition_adapter.selectors import focus_dimensions, focus_measures
from runtime_query_engine import default_engine


@pytest.fixture()
def growth_db(tmp_path):
    """Orders fact + customers dim. North dominates revenue and ramps over time."""
    db = tmp_path / "cog.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT, region TEXT)"))
        c.execute(text("""CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY, order_date DATE,
            customer_id INTEGER REFERENCES customers(customer_id),
            revenue REAL, cost REAL
        )"""))
        c.execute(text("INSERT INTO customers VALUES (1,'A','North'),(2,'B','South'),(3,'C','North')"))
        # 8 months; North (cust 1,3) grows fast and is the bulk of revenue.
        rid = 1
        for month in range(1, 9):
            for cust, region_rev, cost in [(1, 100 * month, 40 * month),
                                           (3, 80 * month, 30 * month),
                                           (2, 40, 30)]:
                c.execute(text("INSERT INTO orders VALUES (:o,:d,:c,:r,:co)"),
                          {"o": rid, "d": f"2024-{month:02d}-15", "c": cust,
                           "r": float(region_rev), "co": float(cost)})
                rid += 1
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="Cog")


def test_focus_selection(growth_db):
    bundle = default_engine.get_bundle(growth_db)
    measures = focus_measures(bundle.model, bundle.catalog)
    dims = focus_dimensions(bundle.model)
    assert "Revenue" in measures
    assert "Region" in dims


def test_cross_entity_segment_finding(growth_db):
    """Revenue by Region requires the orders→customers join; the leader is North."""
    fb = derive_findings(growth_db)
    seg = [f for f in fb.findings if f.dimension == "Region" and f.column == "Revenue"]
    assert seg, "expected a Revenue-by-Region segment finding"
    assert "North" in seg[0].detail
    assert seg[0].signal_type == "top_performer"
    # concentration share is the magnitude
    assert seg[0].magnitude_pct and seg[0].magnitude_pct > 50


def test_metric_aware_ratio_is_spread_not_total(growth_db):
    """Margin % by Region must be a SPREAD finding — ratios are never totaled."""
    fb = derive_findings(growth_db)
    margin = [f for f in fb.findings
              if f.column == "Margin %" and f.dimension == "Region"]
    assert margin, "expected a Margin %-by-Region finding"
    assert "spread" in margin[0].detail.lower() or "ranges from" in margin[0].detail.lower()
    assert margin[0].signal_type == "outlier_high"


def test_trend_finding_detected(growth_db):
    fb = derive_findings(growth_db)
    trend = [f for f in fb.findings if f.kind == "kpi_move" and f.column == "Revenue"]
    assert trend, "expected a Revenue trend finding"
    assert trend[0].magnitude_pct is not None and trend[0].magnitude_pct > 0  # growing


def test_archetype_derived_from_semantic_findings(growth_db):
    fb = derive_findings(growth_db)
    assert fb.archetype in ("growth_story", "opportunity", "turnaround", "steady_state", "risk_alert")
    # Growth-heavy data should not read as a risk alert.
    assert fb.archetype != "risk_alert"


def test_bundle_records_reasoning_trail(growth_db):
    fb = derive_findings(growth_db)
    assert fb.time_dimension is not None
    assert fb.measures_considered and fb.dimensions_considered
    assert any(e.purpose == "segment" for e in fb.explored)
    assert fb.source_name


# ── Phase 34: trust gate on the semantic finding path ──────────────────────────────
# Every semantic finding must pass through the SAME validators the legacy path uses.
# This fixture reproduces the Chinook contamination: a dimension whose dominant member
# is NULL, plus a technical metadata measure that must never become a KPI/finding.

@pytest.fixture()
def contaminated_db(tmp_path):
    """Orders where the dominant-revenue customer has a NULL region (98% of revenue),
    plus a `milliseconds` technical column. Mirrors Chinook Track.Composer / Milliseconds."""
    db = tmp_path / "dirty.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT, region TEXT)"))
        c.execute(text("""CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY, order_date DATE,
            customer_id INTEGER REFERENCES customers(customer_id),
            revenue REAL, milliseconds REAL
        )"""))
        # Customer 1 carries ~98% of revenue and has a NULL region.
        c.execute(text("INSERT INTO customers VALUES (1,'Big',NULL),(2,'B','South'),(3,'C','North')"))
        rid = 1
        for month in range(1, 9):
            for cust, rev in [(1, 1000.0), (2, 10.0), (3, 10.0)]:
                c.execute(text("INSERT INTO orders VALUES (:o,:d,:c,:r,:ms)"),
                          {"o": rid, "d": f"2024-{month:02d}-15", "c": cust,
                           "r": rev, "ms": 630000.0})
                rid += 1
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="Dirty")


def test_null_member_never_named_in_any_finding(contaminated_db):
    """The NULL-dominant region must NOT surface as 'None accounts for 98% ...'."""
    fb = derive_findings(contaminated_db)
    for f in fb.findings:
        blob = f"{f.title} {f.detail}".lower()
        assert "none accounts for" not in blob
        assert "null accounts for" not in blob
        # the leader of a region concentration finding must be a real member, never NULL
        if f.dimension == "Region" and f.signal_type == "top_performer":
            assert "none" not in f.title.lower()


def test_technical_column_never_becomes_a_finding(contaminated_db):
    """`milliseconds` is technical metadata — it must never be a measure or finding."""
    fb = derive_findings(contaminated_db)
    assert not any("millisecond" in m.lower() for m in fb.measures_considered)
    assert not any("millisecond" in f.column.lower() for f in fb.findings)


def test_contaminated_dimension_does_not_force_a_positive_archetype(contaminated_db):
    """Removing the phantom 98% positive finding lets the real (flat/negative) signal
    drive archetype selection — never a growth_story off a NULL concentration."""
    fb = derive_findings(contaminated_db)
    assert fb.archetype != "growth_story"
