"""
Connectors API (Phase 20, slices 1–2).

Thin, registry-driven surface over the data connector + schema discovery layers.
Endpoints are deterministic structure-readers — they introspect and classify, they
do NOT run analytical queries (that arrives with the safe query planner). Blocking
driver calls run via FastAPI's threadpool (plain ``def`` handlers).

  GET  /api/connectors/kinds       — supported source kinds
  POST /api/connectors/test        — reachability / credential check
  POST /api/connectors/introspect  — tables + columns + declared relationships
  POST /api/connectors/discover    — introspect + semantic discovery profiles
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from pydantic import BaseModel, Field

from data_connectors import (
    ConnectionConfig,
    ConnectorError,
    SourceDescriptor,
    SourceKind,
    get_connector,
    supported_kinds,
)
from analytics_cache import default_cache
from query_planner import PlanValidationError, QuerySpec
from relationship_engine import build_relationship_graph
from relationship_engine.models import RelationshipGraph
from runtime_query_engine import default_engine
from runtime_query_engine.models import QueryResult
from connector_forecasting import forecast_semantic
from connector_forecasting.models import ConnectorForecastResult
from metric_intelligence import build_metric_ranking
from metric_intelligence.models import MetricRanking
from grain_intelligence import analyze_grain
from grain_intelligence.models import GrainProfile
from time_intelligence import compute_time_intelligence
from time_intelligence.models import SemanticTimeComparison
from drill_intelligence import detect_drill_paths
from drill_intelligence.models import DrillPath
from dashboard_intelligence import ExecutiveFilterSet, parse_dashboard_intent, plan_filters
from query_dashboard.builder import _distinct_values
from query_dashboard.forecast_enrich import forecasts_for
from query_dashboard import build_query_dashboard
from query_presentation import build_query_presentation_with_forecast
from semantic_cognition_adapter import derive_findings
from semantic_cognition_adapter.models import FindingBundle
from schema_discovery import discover_source
from schema_discovery.models import SemanticTableProfile
from semantic_model import build_semantic_model, drop_views
from semantic_model.models import SemanticModel

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/connectors", tags=["connectors"])


@router.get("/kinds")
def list_kinds() -> dict[str, list[str]]:
    """Source kinds the registry can build a connector for."""
    return {"kinds": [k.value for k in supported_kinds()]}


@router.post("/test")
def test_connection(config: ConnectionConfig) -> dict[str, object]:
    """Verify the source is reachable / the file exists. Never leaks driver internals."""
    try:
        with get_connector(config) as conn:
            ok = conn.test_connection()
        return {"ok": bool(ok), "kind": config.kind.value}
    except ConnectorError as exc:
        return {"ok": False, "kind": config.kind.value, "error": str(exc)}


@router.post("/introspect", response_model=SourceDescriptor)
def introspect(config: ConnectionConfig, sample_size: int | None = None) -> SourceDescriptor:
    """Full structural introspection: tables, columns, declared FK relationships."""
    try:
        with get_connector(config) as conn:
            return conn.introspect(sample_size=sample_size)
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/discover", response_model=list[SemanticTableProfile])
def discover(config: ConnectionConfig, sample_size: int | None = None) -> list[SemanticTableProfile]:
    """Introspect, then classify each table into its semantic/analytical profile."""
    try:
        with get_connector(config) as conn:
            source = conn.introspect(sample_size=sample_size)
        _, profiles = drop_views(source, discover_source(source))
        return profiles
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/relationships", response_model=RelationshipGraph)
def relationships(config: ConnectionConfig, sample_size: int | None = None) -> RelationshipGraph:
    """Detect joins (declared + inferred), cardinality, hierarchies, fan-trap risk."""
    try:
        with get_connector(config) as conn:
            source = conn.introspect(sample_size=sample_size)
        source, profiles = drop_views(source, discover_source(source))
        return build_relationship_graph(source, profiles)
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/model", response_model=SemanticModel)
def model(config: ConnectionConfig, sample_size: int | None = None) -> SemanticModel:
    """
    Full pipeline → the business-entity semantic model: entities, typed measures,
    dimensions, hierarchies, derived metrics. The analytical source of truth.
    """
    try:
        with get_connector(config) as conn:
            source = conn.introspect(sample_size=sample_size)
        source, profiles = drop_views(source, discover_source(source))
        graph = build_relationship_graph(source, profiles)
        return build_semantic_model(source, profiles, graph)
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc


class QueryRequest(BaseModel):
    config: ConnectionConfig
    spec: QuerySpec
    use_cache: bool = True


@router.post("/query", response_model=QueryResult)
def query(req: QueryRequest) -> QueryResult:
    """
    Run a semantic query through the runtime engine: builds (and caches) the model,
    plans, and executes (SQL for warehouses, pandas for files). The spec references
    model names only — no raw or LLM-authored SQL is accepted anywhere on this path.
    """
    try:
        return default_engine.run(req.config, req.spec, use_cache=req.use_cache)
    except PlanValidationError as exc:
        raise HTTPException(422, {"errors": exc.errors}) from exc
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc


class FindingsRequest(BaseModel):
    config: ConnectionConfig
    time_grain: str = "month"


@router.post("/findings", response_model=FindingBundle)
def findings(req: FindingsRequest) -> FindingBundle:
    """
    Derive ranked, cross-entity, metric-aware business findings + a story archetype
    from the semantic runtime — the unified cognition input for narratives, dashboards,
    presentations, and the studio.
    """
    try:
        return derive_findings(req.config, time_grain=req.time_grain)
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc


class DashboardRequest(BaseModel):
    config: ConnectionConfig
    theme: str | None = None
    verbosity: str = "medium"
    time_grain: str = "month"
    prompt: str | None = None


@router.post("/dashboard")
async def dashboard(req: DashboardRequest) -> dict:
    """
    Generate a full DashboardSchema from the semantic runtime — KPIs, charts, insights,
    and a table all backed by metric-correct semantic queries (req #3). Same schema the
    frontend renders for CSV dashboards; here it's sourced from the semantic model.

    ``prompt`` drives the prompt-aware Executive Dashboard Intelligence layer (Phase 22.5):
    the analytical themes the dashboard must cover. The Forecast & Outlook section is
    enriched with server-side Mamba projections (slice 5).
    """
    try:
        params = dict(theme=req.theme, verbosity=req.verbosity, time_grain=req.time_grain,
                      prompt=req.prompt)
        # Phase 28: build the shared intelligence ONCE (plan + bundle + forecast), then have the
        # dashboard CONSUME it — planner-driven, bundle-driven, single forecast. No re-derive.
        from intelligence_layer import build_semantic_intelligence
        intel = await build_semantic_intelligence(
            req.config, prompt=req.prompt, time_grain=req.time_grain)
        schema = build_query_dashboard(
            req.config, forecasts=intel.forecasts, fb=intel.findings, ranking=intel.ranking,
            bundle=intel.bundle, plan=intel.plan, **params)
        # Register config + params so the filter bar can recompute this dashboard (slice 3).
        from api.dashboard import register_semantic_dashboard
        register_semantic_dashboard(schema, req.config, params)
        return schema
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc


class PresentationRequest(BaseModel):
    config: ConnectionConfig
    verbosity: str = "medium"
    theme: str | None = None
    archetype_override: str | None = None
    time_grain: str = "month"


@router.post("/presentation")
async def presentation(req: PresentationRequest) -> dict:
    """
    Generate a full PresentationSchema from the semantic runtime (req #4): findings,
    archetype, paced slides, and visual intent all run through the existing narrative
    engine, fed by a metric-aware semantic frame. The forecast slide carries a live
    Mamba SSM projection.
    """
    try:
        return await build_query_presentation_with_forecast(
            req.config, verbosity=req.verbosity, theme=req.theme,
            archetype_override=req.archetype_override, time_grain=req.time_grain,
        )
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc


class ForecastRequest(BaseModel):
    config: ConnectionConfig
    measure: str
    group_by: str | None = None
    time_grain: str = "month"
    horizon: int = 12


@router.post("/forecast", response_model=ConnectorForecastResult)
async def forecast(req: ForecastRequest) -> ConnectorForecastResult:
    """
    Forecast a semantic measure with the Mamba SSM — overall or per segment
    (``group_by``), grain-aware, on data from any connected source (req #5).
    """
    try:
        return await forecast_semantic(
            req.config, req.measure, group_by=req.group_by,
            time_grain=req.time_grain, horizon=req.horizon,
        )
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/metrics", response_model=MetricRanking)
def metrics(config: ConnectionConfig) -> MetricRanking:
    """
    The metric intelligence ranking (Phase 22 slice 2): every measure's semantic role,
    importance tier/score, and the per-fact headline/secondary/supporting split — the
    single source of truth dashboards, decks, and narratives consume to decide what leads.
    """
    try:
        bundle = default_engine.get_bundle(config)
        return build_metric_ranking(bundle.model, bundle.catalog)
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/grain", response_model=GrainProfile)
def grain(config: ConnectionConfig) -> GrainProfile:
    """
    The grain intelligence verdict (Phase 22 slice 4): the chosen primary fact, its inferred
    business grain label ("Order Line"), the per-candidate signal scores, and a selection
    reason — explainability for debugging and future UI transparency.
    """
    try:
        bundle = default_engine.get_bundle(config)
        return analyze_grain(bundle.model)
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc


class TimeRequest(BaseModel):
    config: ConnectionConfig
    measure: str | None = None          # defaults to the headline metric
    time_dim: str | None = None         # defaults to the primary date role


@router.post("/time", response_model=list[SemanticTimeComparison])
def time_intelligence(req: TimeRequest) -> list[SemanticTimeComparison]:
    """
    Semantic time intelligence (Phase 22 slice 6): MoM/QoQ/YoY/MTD/QTD/YTD/previous-period
    comparisons for a measure along a date role — the reusable source of truth for KPI
    deltas, narrative phrasing, and the stat-climax. Computed in Python over the runtime's
    bucketed series, so results are identical across every connector.
    """
    try:
        bundle = default_engine.get_bundle(req.config)
        measure = req.measure
        if measure is None:
            ranking = build_metric_ranking(bundle.model, bundle.catalog)
            measure = ranking.ranked_names()[0] if ranking.profiles else None
        if measure is None:
            return []
        return compute_time_intelligence(req.config, measure, time_dim=req.time_dim)
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/filters", response_model=ExecutiveFilterSet)
def filters(config: ConnectionConfig, prompt: str | None = None) -> ExecutiveFilterSet:
    """
    The curated executive filter bar (Phase 22.5 slice 3): a ranked, prompt-aware
    ExecutiveFilterSet split into primary_filters (rendered by default) and
    secondary_filters (available but tucked away). Ranked by dimension quality, drill
    importance, prompt relevance, and cardinality fit — five excellent filters over
    twenty-five mediocre ones. Connector-agnostic.
    """
    try:
        bundle = default_engine.get_bundle(config)
        ranking = build_metric_ranking(bundle.model, bundle.catalog)
        intent = parse_dashboard_intent(prompt)
        return plan_filters(
            bundle.model, bundle.catalog, ranking, intent, graph=bundle.graph,
            distinct_values=lambda d: _distinct_values(config, d, _headline(ranking)),
        )
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc


def _headline(ranking) -> str | None:
    names = ranking.ranked_names()
    return names[0] if names else None


@router.post("/drill", response_model=list[DrillPath])
def drill_paths(config: ConnectionConfig) -> list[DrillPath]:
    """
    Drill hierarchies (Phase 22 slice 8): entity (Category ▸ Product), geographic
    (Country ▸ City), and per-date-role calendars (Year ▸ Month) — how users move from
    summary to detail, with parent/child levels + confidence, shared across all surfaces.
    """
    try:
        bundle = default_engine.get_bundle(config)
        return detect_drill_paths(bundle.model, bundle.graph)
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/cache/stats")
def cache_stats() -> dict:
    """Model/query/forecast cache hit-rates and sizes — runtime observability."""
    return default_cache.stats()


@router.post("/cache/clear")
def cache_clear() -> dict:
    """Flush all analytics caches (model + query)."""
    default_cache.clear()
    return {"cleared": True}
