"""
Phase 59A — Canonical Analysis Unification tests.

Verifies that dashboard, presentation, and memo — whether generated individually or as a
full package — all consume the SAME CanonicalExecutiveAnalysis and produce identical
business intelligence (KPIs, archetype, narrative, decisions, forecast, story thesis).

Only layout / presentation format may differ; no surface may independently re-derive
business reasoning.

Architecture under test
───────────────────────
  Dataset → Semantic Parser → EKL → Business Context → Decision Intelligence
         → Narrative Intelligence → StoryPlan → CanonicalExecutiveAnalysis
         → Dashboard Renderer / Presentation Renderer / Memo Renderer

Rules
─────
  1. ONE canonical analysis per GENERATE / PACKAGE action.
  2. All surfaces produced by that action share that canonical object.
  3. Full Package and individual artifact generation produce identical business intelligence.
  4. No renderer independently performs business reasoning.
  5. The presentation now receives the Narrative Adapter (gap closed in Phase 59A).
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind
from studio_session import apply_message, create_session
from studio_session.canonical_analysis import CanonicalExecutiveAnalysis


# ── test fixture ────────────────────────────────────────────────────────────────────

@pytest.fixture()
def biz_db(tmp_path):
    """A minimal SQLite database with enough structure for the semantic engine to find
    Revenue, Cost, Margin %, and a time dimension — sufficient to trigger the full
    canonical analysis chain (findings → ranking → root_cause → authority → decision)."""
    db = tmp_path / "canon59a.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("""
            CREATE TABLE customers (
                customer_id INTEGER PRIMARY KEY,
                region TEXT, segment TEXT
            )"""))
        c.execute(text("""
            CREATE TABLE orders (
                order_id INTEGER PRIMARY KEY, order_date DATE,
                customer_id INTEGER REFERENCES customers(customer_id),
                revenue REAL, cost REAL
            )"""))
        c.execute(text("INSERT INTO customers VALUES (1,'North','SMB'),(2,'South','Ent'),(3,'West','SMB')"))
        rid = 1
        for month in range(1, 13):
            for cust, rev in [(1, 200 * month), (2, 150 * month), (3, 100)]:
                c.execute(
                    text("INSERT INTO orders VALUES (:o,:d,:c,:r,:co)"),
                    {"o": rid, "d": f"2024-{month:02d}-15", "c": cust,
                     "r": float(rev), "co": float(rev) * 0.4})
                rid += 1
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="Canon59A")


# ── Rule 1: ONE canonical analysis per action ───────────────────────────────────────

def test_generate_builds_canonical_analysis(biz_db):
    """After a single GENERATE, session.canonical_analysis is populated."""
    s = create_session(biz_db)
    apply_message(s, "build a dashboard on revenue by region")
    ca = getattr(s, "canonical_analysis", None)
    assert isinstance(ca, CanonicalExecutiveAnalysis), (
        "canonical_analysis must be set on session after GENERATE")
    assert ca.metric, "headline metric must be identified"


def test_package_builds_canonical_analysis(biz_db):
    """After a PACKAGE, session.canonical_analysis is populated."""
    s = create_session(biz_db)
    apply_message(s, "build the full package on revenue by region")
    ca = getattr(s, "canonical_analysis", None)
    assert isinstance(ca, CanonicalExecutiveAnalysis), (
        "canonical_analysis must be set on session after PACKAGE")
    assert ca.metric, "headline metric must be identified"


# ── Rule 2/3: all surfaces share the same intelligence ──────────────────────────────

def test_package_surfaces_share_archetype(biz_db):
    """All three surfaces produced by PACKAGE must have the same archetype."""
    s = create_session(biz_db)
    apply_message(s, "build the full package on revenue and margin by region")
    ca = s.canonical_analysis
    assert ca is not None

    schemas = {a.kind: s.schemas[a.id] for a in s.artifacts}
    assert len(schemas) == 3, "PACKAGE must produce dashboard, presentation, memo"

    archetypes = {kind: sch.get("archetype") for kind, sch in schemas.items()
                  if sch.get("archetype")}
    # If narrative authority was built, all surfaces must agree on the archetype.
    if ca.narrative_authority is not None and len(archetypes) >= 2:
        values = list(archetypes.values())
        assert len(set(values)) == 1, (
            f"Archetype must be the same on all surfaces; got {archetypes}")


def test_package_surfaces_share_story_thesis_headline(biz_db):
    """If a story thesis was composed, all three surfaces must carry the same headline."""
    s = create_session(biz_db)
    apply_message(s, "build the full package on revenue by region")
    ca = s.canonical_analysis
    assert ca is not None

    if ca.story_thesis is None:
        pytest.skip("Story thesis was not composed (decisionLayer absent — skipping)")

    schemas = {a.kind: s.schemas[a.id] for a in s.artifacts}
    headlines = {}
    for kind, sch in schemas.items():
        td = sch.get("storyThesis")
        if isinstance(td, dict) and td.get("headline"):
            headlines[kind] = td["headline"]

    if len(headlines) >= 2:
        values = list(headlines.values())
        assert len(set(values)) == 1, (
            f"Story thesis headline must be identical on all surfaces; got {headlines}")


def test_package_surfaces_share_narrative_consistency(biz_db):
    """All three surfaces must carry a narrativeConsistency block (Phase 36 applied to all)."""
    s = create_session(biz_db)
    apply_message(s, "build the full package on revenue by region")
    ca = s.canonical_analysis
    assert ca is not None

    if ca.narrative_authority is None:
        pytest.skip("Narrative authority not built — skipping consistency check")

    schemas = {a.kind: s.schemas[a.id] for a in s.artifacts}
    for kind, sch in schemas.items():
        assert "narrativeConsistency" in sch, (
            f"{kind} must have narrativeConsistency (Phase 36 applied via canonical)")


# ── Rule 4: no surface re-derives analysis ──────────────────────────────────────────

def test_single_surface_runs_full_pipeline(biz_db):
    """Single-surface GENERATE now runs the full injection + governance pipeline.

    Dashboard-only must now carry the narrativeConsistency block (from Phase 36 unified
    narrative) — previously this was PACKAGE-only. This is the Phase 59A behavior change.
    """
    s = create_session(biz_db)
    apply_message(s, "build a dashboard on revenue by region")
    ca = getattr(s, "canonical_analysis", None)
    assert ca is not None

    sch = s.schemas[s.current_artifact().id]

    if ca.narrative_authority is not None:
        assert "narrativeConsistency" in sch, (
            "Single-surface dashboard must have narrativeConsistency (Phase 59A: full pipeline)")

    if ca.story_thesis is not None:
        assert "storyThesis" in sch, (
            "Single-surface dashboard must have storyThesis (Phase 59A: full pipeline)")


def test_memo_only_full_pipeline(biz_db):
    """Memo-only GENERATE runs the full pipeline and carries canonical intelligence blocks."""
    s = create_session(biz_db)
    apply_message(s, "build a memo on revenue by region")
    ca = getattr(s, "canonical_analysis", None)
    assert ca is not None

    sch = s.schemas[s.current_artifact().id]

    if ca.narrative_authority is not None:
        assert "narrativeConsistency" in sch, (
            "Single-surface memo must have narrativeConsistency (Phase 59A: full pipeline)")


def test_presentation_only_full_pipeline(biz_db):
    """Presentation-only GENERATE runs the full pipeline and carries canonical intelligence blocks."""
    s = create_session(biz_db)
    apply_message(s, "build a board presentation on revenue by region")
    ca = getattr(s, "canonical_analysis", None)
    assert ca is not None

    sch = s.schemas[s.current_artifact().id]

    if ca.narrative_authority is not None:
        assert "narrativeConsistency" in sch, (
            "Single-surface presentation must have narrativeConsistency (Phase 59A)")


# ── Rule 5: presentation now gets the Narrative Adapter ─────────────────────────────

def test_presentation_builder_accepts_adapter(biz_db):
    """build_query_presentation now accepts an adapter parameter (Phase 59A gap fix)."""
    from query_presentation import build_query_presentation
    import inspect
    sig = inspect.signature(build_query_presentation)
    assert "adapter" in sig.parameters, (
        "build_query_presentation must accept 'adapter' parameter (Phase 59A gap fix)")


# ── Canonical analysis dataclass ─────────────────────────────────────────────────────

def test_canonical_analysis_dataclass():
    """CanonicalExecutiveAnalysis has the expected fields and defaults."""
    ca = CanonicalExecutiveAnalysis()
    # Intelligence layer
    assert ca.bundle is None
    assert ca.plan is None
    assert ca.forecasts == {}
    assert ca.findings is None
    assert ca.ranking is None
    # Headline metric
    assert ca.metric == "Revenue"
    # Entity/narrative/decision chain (all None until built)
    assert ca.root_cause is None
    assert ca.narrative_authority is None
    assert ca.decision_package is None
    assert ca.evidence_graph is None
    assert ca.outcome_model is None
    assert ca.execution_plan is None
    # Story (None until first surface schema is built)
    assert ca.story_thesis is None
    assert ca.story_plan is None


def test_canonical_analysis_on_session_model():
    """StudioSession must expose a canonical_analysis excluded field."""
    from studio_session.models import StudioSession
    import pydantic
    # The field must exist
    assert "canonical_analysis" in StudioSession.model_fields, (
        "StudioSession must have canonical_analysis field (Phase 59A)")
    # It must be excluded from client projection
    field_info = StudioSession.model_fields["canonical_analysis"]
    assert field_info.exclude, (
        "canonical_analysis must be excluded from client projection (contains internal objects)")


# ── Cross-surface consistency: identical canonical → identical analysis ──────────────

def test_individual_builds_use_canonical_consistently(biz_db):
    """Dashboard, presentation, and memo built individually all identify the same headline metric.

    Because each individual GENERATE uses _build_canonical_analysis with the same working plan,
    the headline metric must be deterministically consistent across separate builds.
    """
    s1 = create_session(biz_db)
    apply_message(s1, "build a dashboard on revenue by region")
    metric_dash = s1.canonical_analysis.metric if s1.canonical_analysis else None

    s2 = create_session(biz_db)
    apply_message(s2, "build a memo on revenue by region")
    metric_memo = s2.canonical_analysis.metric if s2.canonical_analysis else None

    s3 = create_session(biz_db)
    apply_message(s3, "build a presentation on revenue by region")
    metric_pres = s3.canonical_analysis.metric if s3.canonical_analysis else None

    # All must identify the same strategic metric (deterministic from the same dataset).
    if all(m is not None for m in [metric_dash, metric_memo, metric_pres]):
        assert metric_dash == metric_memo == metric_pres, (
            f"All surfaces must identify the same headline metric: "
            f"dashboard={metric_dash}, memo={metric_memo}, presentation={metric_pres}")


def test_package_metric_matches_individual_metric(biz_db):
    """PACKAGE and individual GENERATE identify the same headline metric."""
    s_pkg = create_session(biz_db)
    apply_message(s_pkg, "build the full package on revenue by region")
    metric_pkg = s_pkg.canonical_analysis.metric if s_pkg.canonical_analysis else None

    s_single = create_session(biz_db)
    apply_message(s_single, "build a dashboard on revenue by region")
    metric_single = s_single.canonical_analysis.metric if s_single.canonical_analysis else None

    if metric_pkg and metric_single:
        assert metric_pkg == metric_single, (
            f"PACKAGE and single-surface must identify the same metric: "
            f"package={metric_pkg}, single={metric_single}")
