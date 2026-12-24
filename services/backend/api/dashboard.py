"""
Dashboard API — Phase 9a: file-based registry.

Registry loads DashboardSchema JSON files from data/dashboards/ at startup.
Each file must contain a JSON object with a "dashboardId" key.

Phase 9b migration path: replace REGISTRY lookups with async DB queries.
The API contract (endpoints, response shape) does not change.
"""

import json
import logging
import re
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from dataset_parser.parser import parse_file
from models.dataset import Dataset
from dashboard_runtime import apply_filters, recompute_narrative, recompute_widgets
from observability import timed
from schema_assembler.cognition import get_profile
from schema_assembler.data_computer import compute_chart_data, compute_kpi_data
from semantic_parser.models import ChartType, VizRecommendation
from semantic_parser.parser import run_semantic_parse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["dashboard"])

# ── Registry ──────────────────────────────────────────────────────────────────

_REGISTRY: dict[str, dict[str, Any]] = {}
_DASH_DIR = Path(__file__).parent.parent / "data" / "dashboards"

# Semantic (connector-backed) dashboards have no source DataFrame — interactive filtering
# recomputes by re-running the semantic builder with filter predicates. We keep the
# generation inputs (connector config + build params) keyed by dashboard id so the
# existing /dashboard/{id}/query path can recompute them (Phase 22.5 slice 3).
_SEM_DASHBOARDS: dict[str, dict[str, Any]] = {}


def _save_dashboard(dashboard_id: str, schema: dict[str, Any]) -> None:
    """Write dashboard schema to disk (create or overwrite)."""
    _DASH_DIR.mkdir(parents=True, exist_ok=True)
    (_DASH_DIR / f"{dashboard_id}.json").write_text(
        json.dumps(schema, ensure_ascii=False, default=str), encoding="utf-8")


def register_semantic_dashboard(schema: dict[str, Any], config, params: dict[str, Any]) -> None:
    """Record a semantic dashboard's config + build params so it can be recomputed under
    filters. Also registers the schema for GET /dashboard/{id} (same viewer as CSV)."""
    did = schema.get("dashboardId")
    if not did:
        return
    _REGISTRY[did] = schema
    _SEM_DASHBOARDS[did] = {"config": config, "params": dict(params)}


def _load_registry() -> None:
    """Load all dashboard JSON files from data/dashboards/ into memory."""
    if not _DASH_DIR.exists():
        logger.warning("data/dashboards/ not found — dashboard registry is empty")
        return
    for path in sorted(_DASH_DIR.glob("*.json")):
        try:
            schema: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
            dashboard_id: str | None = schema.get("dashboardId")
            if not dashboard_id:
                logger.warning("Skipping %s — missing 'dashboardId' field", path.name)
                continue
            if schema.get("deleted_at"):
                logger.info("Skipping soft-deleted dashboard: %s", dashboard_id)
                continue
            _REGISTRY[dashboard_id] = schema
            logger.info("Dashboard registered: %s (%s)", dashboard_id, path.name)
        except Exception as exc:
            logger.error("Failed to load dashboard %s: %s", path.name, exc)


# Load at module import time so it's available before first request
_load_registry()


# ── Response models ───────────────────────────────────────────────────────────


class DashboardMeta(BaseModel):
    """Lightweight card shown in the dashboard list page."""
    dashboardId: str
    title: str
    description: str | None = None
    industry: str | None = None
    widgetCount: int
    verbosity: str | None = None


# ── Endpoints ─────────────────────────────────────────────────────────────────


@router.get("/dashboards", response_model=list[DashboardMeta])
async def list_dashboards() -> list[DashboardMeta]:
    """
    Return metadata for all registered dashboards.
    Used by the dashboard list page to populate the grid of cards.
    """
    return [
        DashboardMeta(
            dashboardId=s["dashboardId"],
            title=s.get("title", "Untitled"),
            description=s.get("description"),
            industry=s.get("industry"),
            widgetCount=len(s.get("widgets", [])),
            verbosity=s.get("verbosity"),
        )
        for s in _REGISTRY.values()
    ]


@router.get("/dashboard/{dashboard_id}", response_model=dict[str, Any])
async def get_dashboard(dashboard_id: str) -> dict[str, Any]:
    """
    Return the full DashboardSchema for a given ID.

    Shape matches the TypeScript DashboardSchema contract exactly.
    The frontend renders it without transformation.
    """
    schema = _REGISTRY.get(dashboard_id)
    if schema is None:
        available = list(_REGISTRY.keys())
        raise HTTPException(
            status_code=404,
            detail={
                "message": f"Dashboard '{dashboard_id}' not found.",
                "available": available,
            },
        )
    return schema


# ── Artifact management (Phase 25) ─────────────────────────────────────────────

class PatchArtifactRequest(BaseModel):
    title: str


@router.delete("/dashboard/{dashboard_id}")
async def delete_dashboard(dashboard_id: str) -> dict:
    """Hard-delete: removes the dashboard file from disk and evicts it from the live registry."""
    if dashboard_id not in _REGISTRY:
        raise HTTPException(404, f"Dashboard '{dashboard_id}' not found")
    _REGISTRY.pop(dashboard_id, None)
    _SEM_DASHBOARDS.pop(dashboard_id, None)
    (_DASH_DIR / f"{dashboard_id}.json").unlink(missing_ok=True)
    return {"deleted": dashboard_id}


@router.patch("/dashboard/{dashboard_id}")
async def rename_dashboard(dashboard_id: str, req: PatchArtifactRequest) -> dict:
    """Rename a dashboard (update its title field)."""
    schema = _REGISTRY.get(dashboard_id)
    if schema is None:
        raise HTTPException(404, f"Dashboard '{dashboard_id}' not found")
    new_title = req.title.strip()
    if not new_title:
        raise HTTPException(422, "title must not be empty")
    schema["title"] = new_title
    _save_dashboard(dashboard_id, schema)
    return {"dashboardId": dashboard_id, "title": new_title}


@router.post("/dashboard/{dashboard_id}/duplicate")
async def duplicate_dashboard(dashboard_id: str) -> dict:
    """Duplicate a dashboard with a new id — preserves all widgets and layout."""
    import copy
    source = _REGISTRY.get(dashboard_id)
    if source is None:
        raise HTTPException(404, f"Dashboard '{dashboard_id}' not found")
    new_id = f"dash-dup-{uuid.uuid4().hex[:8]}"
    dup = copy.deepcopy(source)
    dup["dashboardId"] = new_id
    dup["title"] = f"Copy of {dup.get('title', 'Dashboard')}"
    dup.pop("deleted_at", None)
    _REGISTRY[new_id] = dup
    _save_dashboard(new_id, dup)
    return {"dashboardId": new_id, "title": dup["title"]}


# ── Interactive filtering ───────────────────────────────────────────────────────


class DashboardQueryRequest(BaseModel):
    """Active interaction state for a recompute.

    filters          — field → chosen value (string / list / {start,end} / {min,max})
    cognitionMode    — conversational override of the narrative detail level
    archetypeOverride— conversational override of the narrative frame ("as a risk story")
    """
    filters: dict[str, Any] = {}
    cognitionMode: str | None = None
    archetypeOverride: str | None = None


@router.post("/dashboard/{dashboard_id}/query", response_model=dict[str, Any])
async def query_dashboard(
    dashboard_id: str,
    req: DashboardQueryRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """
    Apply the active filter state to the source dataset and return recomputed
    widget data — { widgetData: { widgetId: computedData }, rowCount, totalRows }.

    Widgets carry aggregated data, so filtering recomputes from the raw rows using
    the same compute_* helpers as generation. Forecast/insight widgets are unchanged.
    """
    schema = _REGISTRY.get(dashboard_id)
    if schema is None:
        raise HTTPException(404, f"Dashboard '{dashboard_id}' not found.")

    # Semantic dashboards recompute by re-running the semantic builder under filters
    # (Phase 22.5 slice 3) — no source DataFrame involved. `_SEM_DASHBOARDS` is populated at
    # generation time, but is in-memory-only (gone after a backend restart, or for any dashboard
    # never regenerated in the current process) — the exact gap the KPI Picker Integration Fix
    # found and fixed for insert-kpi/insert-chart/the picker. Filtering hit the SAME gap
    # (confirmed live: any dashboard with a "cold" cache 400'd on every filter change, with no
    # error shown to the user — `useDashboardRuntime`'s mutation has no `onError`, so the UI
    # just silently kept showing the unfiltered view). Reuse the same dataset_key-string fallback
    # here so filtering works on any csv/excel/sqlite-backed dashboard regardless of process
    # cache state, not just a freshly-generated one.
    if dashboard_id not in _SEM_DASHBOARDS:
        config = _config_from_dataset_id(str(schema.get("datasetId") or ""))
        if config is not None:
            # `synthetic=True` — the real generation params (focus_measures/focus_dimensions/
            # prompt) are NOT recoverable from the persisted schema, so `_recompute_semantic`
            # must use the id-preserving recompute path, not a full rebuild (see its docstring).
            _SEM_DASHBOARDS[dashboard_id] = {
                "config": config,
                "params": {"theme": (schema.get("theme") or {}).get("themeId"),
                          "verbosity": schema.get("verbosity")},
                "synthetic": True,
            }
    if dashboard_id in _SEM_DASHBOARDS:
        return _recompute_semantic(dashboard_id, schema, req)

    dataset_id = schema.get("datasetId")
    if not dataset_id:
        raise HTTPException(
            400,
            "This dashboard predates interactive filtering — regenerate it to enable filters.",
        )

    try:
        dataset = await db.get(Dataset, uuid.UUID(str(dataset_id)))
    except ValueError:
        raise HTTPException(400, "Dashboard has an invalid datasetId.")
    if not dataset or not dataset.file_path:
        raise HTTPException(404, "Source dataset is no longer available.")

    import aiofiles  # noqa: PLC0415 — deferred to avoid top-level dependency in tests
    async with aiofiles.open(dataset.file_path, "rb") as f:
        content = await f.read()
    df = parse_file(content, dataset.original_filename)

    columns_metadata = dataset.columns_metadata or []
    timings: dict[str, float] = {}

    with timed("parse", timings):
        metadata = run_semantic_parse(df, columns_metadata, dataset_id=str(dataset_id))
    df_filtered = apply_filters(df, schema.get("filters", []), req.filters)

    with timed("widget_recompute", timings):
        widget_data = recompute_widgets(df_filtered, metadata, schema.get("widgets", []))

    # Runtime analytical cognition — re-derive findings/insights/recs/summary for the
    # filtered view via the existing semantic reasoning (deterministic, no LLM).
    # Conversational intents can override the cognition depth / narrative frame.
    profile = get_profile(req.cognitionMode or schema.get("verbosity"))
    with timed("narrative", timings):
        narrative = recompute_narrative(
            df_filtered,
            columns_metadata,
            str(dataset_id),
            profile,
            schema.get("industry", "Business"),
            int(len(df)),
            archetype_override=req.archetypeOverride,
        )

    return {
        "widgetData": widget_data,
        "narrative": narrative,
        "rowCount": int(len(df_filtered)),
        "totalRows": int(len(df)),
        "timings": timings,
    }


def _build_semantic_filters(schema: dict[str, Any], req_filters: dict[str, Any]) -> list:
    """Map UI filter values → semantic `Filter` predicates, using each filter's declared type.
    Shared by both recompute strategies below so they can never diverge on filter semantics."""
    from query_planner.models import Filter, FilterOp

    spec_by_field: dict[str, dict] = {}
    for f in [*(schema.get("filters") or []),
              *(schema.get("filterSet", {}).get("secondary") or [])]:
        spec_by_field[f["field"]] = f

    sem_filters: list[Filter] = []
    for field, value in (req_filters or {}).items():
        if value is None:
            continue
        ftype = spec_by_field.get(field, {}).get("type", "multiselect")
        if ftype == "date_range" and isinstance(value, dict):
            start, end = value.get("start"), value.get("end")
            if start and end:
                sem_filters.append(Filter(field=field, op=FilterOp.BETWEEN, value=[start, end]))
            elif start:
                sem_filters.append(Filter(field=field, op=FilterOp.GTE, value=start))
            elif end:
                sem_filters.append(Filter(field=field, op=FilterOp.LTE, value=end))
        elif isinstance(value, list):
            if value:
                sem_filters.append(Filter(field=field, op=FilterOp.IN, value=list(value)))
        elif isinstance(value, dict):                       # numeric slider {min,max}
            lo, hi = value.get("min"), value.get("max")
            if lo is not None and hi is not None:
                sem_filters.append(Filter(field=field, op=FilterOp.BETWEEN, value=[lo, hi]))
            elif lo is not None:
                sem_filters.append(Filter(field=field, op=FilterOp.GTE, value=lo))
            elif hi is not None:
                sem_filters.append(Filter(field=field, op=FilterOp.LTE, value=hi))
        elif isinstance(value, str) and value not in ("", "All"):
            sem_filters.append(Filter(field=field, op=FilterOp.EQ, value=value))
    return sem_filters


def _recompute_widgets_by_metric(config, schema: dict[str, Any], sem_filters: list) -> dict[str, Any]:
    """Recompute THIS schema's own already-existing widgets IN PLACE, keyed by their OWN
    persisted id — never rebuilds a fresh dashboard. Used when the connector config was
    reconstructed from a `datasetId` string rather than the original generation call (the KPI
    Picker Integration Fix's dataset_key fallback), where the ORIGINAL `focus_measures`/
    `focus_dimensions`/`prompt` aren't recoverable — `build_query_dashboard`'s auto-selection can
    then choose a different headline measure / section plan than the original generation did,
    producing widget ids that don't match the persisted schema's at all (confirmed live: a
    fallback-driven `_recompute_semantic` on an HR dashboard returned `kpi_payroll_cost` while the
    persisted schema's KPI widgets were `kpi_employee_attrition_rate` /
    `kpi_employee_retention_rate` / `kpi_absenteeism_rate` — zero overlap, so NONE of the KPI
    cards ever updated under a filter). Reuses the exact per-widget builder functions generation
    itself uses, so scaling/semantic-type/sparkline logic is identical — only the filter
    predicates change."""
    from query_dashboard.builder import _chart_widget, _kpi_widget, _table_widget
    from semantic_cognition_adapter.selectors import primary_time_dimension
    from runtime_query_engine import default_engine

    bundle = default_engine.get_bundle(config)
    time_dim = primary_time_dimension(bundle.model)
    out: dict[str, Any] = {}
    for w in schema.get("widgets") or []:
        wid, wtype = w.get("id"), w.get("type")
        if not wid:
            continue
        try:
            if wtype == "kpi":
                mname = w.get("metric")
                if not mname:
                    continue
                rebuilt = _kpi_widget(config, wid, mname, bundle.catalog, time_dim, "month",
                                     None, filters=sem_filters)
                out[wid] = rebuilt.get("computedData")
            elif wtype == "chart":
                mname, dname = w.get("yAxis"), w.get("xAxis")
                if not mname or not dname:
                    continue
                is_time = dname == time_dim
                rebuilt = _chart_widget(config, wid, mname, dname, w.get("chartType", "bar"),
                                       is_time, "month", filters=sem_filters)
                out[wid] = rebuilt.get("computedData")
            elif wtype == "table":
                cols = w.get("columns") or []
                if len(cols) < 2:
                    continue
                rebuilt = _table_widget(config, cols[0], cols[1:], filters=sem_filters)
                out[wid] = rebuilt.get("computedData")
        except Exception:
            continue          # one widget's recompute failure must never sink the others
    return out


def _recompute_semantic(
    dashboard_id: str, schema: dict[str, Any], req: "DashboardQueryRequest",
) -> dict[str, Any]:
    """Recompute a semantic dashboard's widget data under the active filters. Widget ids are
    deterministic ONLY when `build_query_dashboard` is re-run with the SAME generation params
    the dashboard originally used (`entry["params"]`, real ones for a freshly-generated
    dashboard) — so the freshly-generated case rebuilds the whole dashboard (existing,
    pre-KPI-Picker-Integration-Fix behaviour, unchanged). A `synthetic` entry (populated from a
    reconstructed `datasetId` string, whose real generation params are unknowable) uses the
    id-preserving `_recompute_widgets_by_metric` path instead."""
    from query_dashboard.builder import build_query_dashboard

    entry = _SEM_DASHBOARDS[dashboard_id]
    config, params = entry["config"], entry["params"]
    sem_filters = _build_semantic_filters(schema, req.filters or {})

    timings: dict[str, float] = {}
    if entry.get("synthetic"):
        with timed("widget_recompute", timings):
            widget_data = _recompute_widgets_by_metric(config, schema, sem_filters)
    else:
        with timed("widget_recompute", timings):
            rebuilt = build_query_dashboard(
                config, filters=sem_filters, include_filters=False, **params)
        widget_data = {w["id"]: w["computedData"] for w in rebuilt.get("widgets", [])
                       if "computedData" in w}

    row_count, total_rows = _semantic_counts(config, sem_filters)
    return {
        "widgetData": widget_data,
        "narrative": None,                      # filtered narrative arrives in slice 6
        "rowCount": row_count,
        "totalRows": total_rows,
        "timings": timings,
    }


def _semantic_counts(config, sem_filters) -> tuple[int | None, int | None]:
    """(filtered, total) primary-fact row counts for the filter-bar counter, via a COUNT
    measure when the model has one. Best-effort — returns (None, None) if unavailable."""
    try:
        from metric_intelligence import build_metric_ranking
        from metric_intelligence.models import MetricRole
        from query_planner import QuerySpec
        from runtime_query_engine import default_engine

        bundle = default_engine.get_bundle(config)
        ranking = build_metric_ranking(bundle.model, bundle.catalog)
        counts = [p.name for p in ranking.profiles if p.role is MetricRole.COUNT]
        name = next((c for c in counts if "record" in c.lower()), counts[0] if counts else None)
        if not name:
            return None, None
        total = default_engine.run(config, QuerySpec(measures=[name])).rows
        filt = default_engine.run(config, QuerySpec(measures=[name], filters=sem_filters)).rows
        t = int(total[0][name]) if total and total[0].get(name) is not None else None
        r = int(filt[0][name]) if filt and filt[0].get(name) is not None else None
        return r, t
    except Exception:
        return None, None


# ── Shared dashboard source resolution (KPI Picker Integration Fix) ────────────
# ONE resolution path for insert-kpi / insert-chart / the KPI picker, mirroring the dual-path
# pattern /query already uses (_recompute_semantic vs the CSV Dataset-table path). Previously
# insert-kpi/insert-chart only knew the CSV path (uuid.UUID(datasetId) against the Dataset
# table) — every semantic/studio-session dashboard's datasetId (e.g. "csv:/app/data/hr_data.csv"
# or a sqlite path) is not a UUID, so both endpoints already 400'd on those dashboards before
# this fix. The picker had its OWN separate resolution (_SEM_DASHBOARDS, an in-memory-only cache
# that does not survive a backend restart and is never populated for a dashboard loaded straight
# from the persisted _REGISTRY) — a second, independently-drifting discovery path, exactly the
# anti-pattern this mission's Step 10 architecture forbids. All three now share this one resolver.

class _SemanticSource:
    __slots__ = ("config", "model", "catalog")

    def __init__(self, config, model, catalog):
        self.config = config
        self.model = model
        self.catalog = catalog


class _CSVSource:
    __slots__ = ("df", "metadata")

    def __init__(self, df, metadata):
        self.df = df
        self.metadata = metadata


# `intelligence_layer.dataset_key(config)` stamps every semantic dashboard's `datasetId` as
# f"{config.kind.value}:{file_path|database|...}" (Phase 30.6 identity). That format is
# reversible for the single-value kinds (a bare file path or db file is enough to reconnect) —
# so a dashboard whose `_SEM_DASHBOARDS` entry is gone (backend restart; never regenerated this
# process; an upload rather than one of the fixture datasets) can still be resolved AS LONG AS
# the underlying file is still on disk, instead of permanently 400ing until someone regenerates
# it. DSN-based kinds (postgres/mysql/snowflake/bigquery/redshift) are NOT attempted here — a
# bare database name alone is not enough to safely reconnect (no host/port/credentials), so those
# still fall through to the honest "predates data-backed insertion" error, unchanged from before.
_FILE_BASED_KINDS = {"csv", "excel", "sqlite"}


def _config_from_dataset_id(dataset_id: str) -> "ConnectionConfig | None":
    if ":" not in dataset_id:
        return None
    kind_str, value = dataset_id.split(":", 1)
    if kind_str not in _FILE_BASED_KINDS or not value:
        return None
    from pathlib import Path
    if not Path(value).exists():
        return None
    from data_connectors.models import ConnectionConfig, SourceKind
    kind = SourceKind(kind_str)
    if kind is SourceKind.SQLITE:
        return ConnectionConfig(kind=kind, database=value)
    return ConnectionConfig(kind=kind, file_path=value)


async def _resolve_dashboard_source(dashboard_id: str, schema: dict[str, Any],
                                    db: AsyncSession) -> "_SemanticSource | _CSVSource | None":
    """The ONE source resolution shared by insert-kpi, insert-chart, and the KPI picker.
    Returns ``None`` when nothing resolves (a predates-insertion dashboard, an unavailable
    dataset, or an invalid datasetId) — callers turn that into their own HTTP error."""
    if dashboard_id in _SEM_DASHBOARDS:
        from runtime_query_engine import default_engine
        config = _SEM_DASHBOARDS[dashboard_id]["config"]
        bundle = default_engine.get_bundle(config)
        return _SemanticSource(config, bundle.model, bundle.catalog)

    dataset_id = schema.get("datasetId")
    if not dataset_id:
        return None
    try:
        dataset = await db.get(Dataset, uuid.UUID(str(dataset_id)))
    except ValueError:
        # Not a Dataset-table UUID — try reconstructing a live connector config directly from
        # the dataset_key-format string before giving up (see _config_from_dataset_id above).
        config = _config_from_dataset_id(str(dataset_id))
        if config is None:
            return None
        from runtime_query_engine import default_engine
        bundle = default_engine.get_bundle(config)
        # Cache it so subsequent calls in this process (e.g. the picker's own enrichment call
        # right after an insert) don't need to re-parse the string or re-open the file.
        # `synthetic=True` — see `_recompute_semantic`'s docstring: a `/query` filter recompute
        # on this entry must use the id-preserving path, never a full dashboard rebuild.
        _SEM_DASHBOARDS[dashboard_id] = {"config": config, "params": {}, "synthetic": True}
        return _SemanticSource(config, bundle.model, bundle.catalog)
    if not dataset or not dataset.file_path:
        return None

    import aiofiles  # noqa: PLC0415 — deferred to avoid top-level dependency in tests
    async with aiofiles.open(dataset.file_path, "rb") as f:
        content = await f.read()
    df = parse_file(content, dataset.original_filename)
    metadata = run_semantic_parse(df, dataset.columns_metadata or [], dataset_id=str(dataset_id))
    return _CSVSource(df, metadata)


def _match_measure_name(query: str, names: list[str]) -> str:
    """Same token-overlap matching as `_match_measure` below, for a semantic model's plain
    measure names (no `.column`/`.suggested_title` wrapper). Falls back to the first name so a
    vague or exact-name query still resolves to something, mirroring `_match_measure`'s own
    graceful degrade."""
    tokens = set(re.findall(r"[a-z]+", (query or "").lower()))
    expanded = set(tokens)
    for t in tokens:
        for syns in _METRIC_SYNONYMS.values():
            if t in syns:
                expanded.update(syns)
    best, best_score = None, 0
    for n in names:
        score = sum(1 for w in expanded if w and w in n.lower())
        if score > best_score:
            best, best_score = n, score
    return best or (names[0] if names else "")


def _match_dimension_name(query: str, dims: list[Any]) -> str | None:
    """`_match_dimension`'s semantic-model equivalent — `dims` are `semantic_model.Dimension`
    objects (`.name`/`.cardinality`/`.is_high_cardinality`, no `.top_values`)."""
    tokens = set(re.findall(r"[a-z]+", (query or "").lower()))
    best, best_score = None, 0
    for d in dims:
        score = sum(1 for w in tokens if w and len(w) > 2 and w in d.name.lower())
        if score > best_score:
            best, best_score = d.name, score
    if best is not None:
        return best
    ranked = sorted(dims, key=lambda d: (getattr(d, "is_high_cardinality", False),
                                         getattr(d, "cardinality", None) or 999))
    return ranked[0].name if ranked else None


# ── Semantic widget insertion (Phase 18.5) ──────────────────────────────────────
# "Add a profitability KPI" → match intent to a measure → compute → return a widget.
# The frontend inserts it as an editor override (reversible). Cognition-safe: the data
# is computed by the same compute_kpi_data the generator uses.

_METRIC_SYNONYMS: dict[str, list[str]] = {
    "profit":  ["profit", "profitability", "margin", "earnings", "net"],
    "revenue": ["revenue", "sales", "turnover", "income", "gross"],
    "units":   ["units", "orders", "volume", "quantity", "count", "sold", "transactions"],
    "cost":    ["cost", "costs", "expense", "expenses", "spend", "spending"],
    "price":   ["price", "rate", "value", "amount"],
    "growth":  ["growth", "change", "trend"],
}


def _match_measure(query: str, measures: list[Any]) -> Any:
    """Pick the measure that best matches a free-text intent. Falls back to the top
    KPI-candidate so a vague query ('add a kpi') still inserts something sensible."""
    tokens = set(re.findall(r"[a-z]+", (query or "").lower()))
    expanded = set(tokens)
    for t in tokens:
        for syns in _METRIC_SYNONYMS.values():
            if t in syns:
                expanded.update(syns)

    best, best_score = None, 0
    for m in measures:
        hay = f"{m.column} {m.suggested_title}".lower()
        score = sum(1 for w in expanded if w and w in hay)
        if score > best_score:
            best, best_score = m, score

    if best is None or best_score == 0:
        cands = [m for m in measures if getattr(m, "is_kpi_candidate", False)] or measures
        best = sorted(cands, key=lambda m: (getattr(m, "kpi_rank", 99) or 99))[0]
    return best


class InsertKpiRequest(BaseModel):
    query: str = ""
    kpiName: str | None = None   # exact name from the KPI Picker — skips fuzzy matching entirely


@router.post("/dashboard/{dashboard_id}/insert-kpi", response_model=dict[str, Any])
async def insert_kpi(
    dashboard_id: str,
    req: InsertKpiRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    schema = _REGISTRY.get(dashboard_id)
    if schema is None:
        raise HTTPException(404, f"Dashboard '{dashboard_id}' not found.")
    source = await _resolve_dashboard_source(dashboard_id, schema, db)
    if source is None:
        raise HTTPException(400, "This dashboard predates data-backed insertion — regenerate it.")

    if isinstance(source, _SemanticSource):
        measures = list(source.model.all_measures())
        if not measures:
            raise HTTPException(422, {"message": "No numeric measures available to add."})
        names = [m.name for m in measures]
        name = req.kpiName if req.kpiName in names else _match_measure_name(
            req.query or req.kpiName or "", names)

        from query_dashboard.builder import _kpi_widget
        from semantic_cognition_adapter.selectors import primary_time_dimension
        time_dim = primary_time_dimension(source.model)
        logger.info("Widget factory input (KPI) for %s: kind=semantic name=%s", dashboard_id, name)
        widget = _kpi_widget(source.config, f"kpi-add-{uuid.uuid4().hex[:8]}", name,
                             source.catalog, time_dim, "month", None)
        return {
            "widget": widget,
            "layout": {"w": 3, "h": 2, "minW": 2, "minH": 2},
            "matched": {"column": name, "title": widget.get("title", name)},
        }

    # ── CSV path — unchanged behaviour, now also accepts an exact kpiName from the picker ──
    df, metadata = source.df, source.metadata
    measures = list(metadata.measures)
    if not measures:
        raise HTTPException(422, {"message": "No numeric measures available to add."})

    measure = next((m for m in measures if m.column == req.kpiName), None) if req.kpiName else None
    if measure is None:
        measure = _match_measure(req.query or req.kpiName or "", measures)
    logger.info("Widget factory input (KPI) for %s: kind=csv name=%s", dashboard_id, measure.column)
    computed = compute_kpi_data(df, measure, metadata)

    comparison: dict[str, Any] = {"type": "percentage_change", "previousPeriod": True}
    if computed.changePercent is not None:
        comparison["changePercent"] = computed.changePercent

    widget = {
        "id": f"kpi-add-{uuid.uuid4().hex[:8]}",
        "type": "kpi",
        "section": "executive_summary",
        "title": measure.suggested_title,
        "metric": measure.column,
        "aggregation": measure.aggregation.value,
        "format": measure.format_hint.value,
        "comparison": comparison,
        "computedData": computed.to_dict(),
    }
    return {
        "widget": widget,
        "layout": {"w": 3, "h": 2, "minW": 2, "minH": 2},
        "matched": {"column": measure.column, "title": measure.suggested_title},
    }


# ── Semantic CHART insertion (Phase 18.5) ───────────────────────────────────────
# "Add a revenue trend" / "units by region" / "sales breakdown by category" → match a
# measure (y) + a dimension/time axis (x) + a chart type, synthesize a VizRecommendation,
# and compute it with the same compute_chart_data the generator uses. Inserted as an
# editor override on the frontend (reversible, cognition-safe).

# Words that steer the chart shape. Order matters: trend wins over breakdown.
_TREND_WORDS = ("trend", "over time", "timeline", "time series", "history", "trajectory", "growth", "movement")
_SHARE_WORDS = ("share", "breakdown", "proportion", "split", "composition", "mix", "distribution", "percentage of", "by share")


def _match_dimension(query: str, dimensions: list[Any]) -> Any:
    """Pick the dimension whose name/top-values best match the query; falls back to the
    lowest-cardinality categorical dimension so a vague query still groups sensibly."""
    tokens = set(re.findall(r"[a-z]+", (query or "").lower()))
    best, best_score = None, 0
    for d in dimensions:
        hay = f"{d.column} {' '.join(getattr(d, 'top_values', []) or [])}".lower()
        score = sum(1 for w in tokens if w and len(w) > 2 and w in hay)
        if score > best_score:
            best, best_score = d, score
    if best is not None and best_score > 0:
        return best
    # Prefer a low-cardinality categorical dimension for a readable axis.
    ranked = sorted(
        dimensions,
        key=lambda d: (0 if getattr(d, "cardinality_class", "") == "low" else 1, getattr(d, "cardinality", 999)),
    )
    return ranked[0] if ranked else None


def _plan_chart(query: str, measure: Any, dimensions: list[Any], time_series: Any) -> VizRecommendation:
    """Deterministically choose chart type + axes from the intent. Each branch targets a
    path that compute_chart_data actually fills (donut uses x_column as the dimension)."""
    q = (query or "").lower()
    wants_trend = any(w in q for w in _TREND_WORDS)
    wants_share = any(w in q for w in _SHARE_WORDS)
    dim = _match_dimension(query, dimensions)

    # Trend → temporal line (only if the dataset has a usable date column).
    if (wants_trend or not dim) and time_series and getattr(time_series, "date_column", None):
        return VizRecommendation(
            chart_type=ChartType.LINE, x_column=time_series.date_column, y_column=measure.column,
            group_by=None, confidence=0.8, reason="trend intent → temporal line", priority=1,
        )
    if dim is None:
        raise HTTPException(422, {"message": "No dimension or time axis available to chart."})

    # Share/breakdown → donut (dimension goes in x_column for compute_chart_data).
    if wants_share and getattr(dim, "cardinality", 99) <= 12:
        return VizRecommendation(
            chart_type=ChartType.DONUT, x_column=dim.column, y_column=measure.column,
            group_by=None, confidence=0.75, reason="share intent → donut", priority=1,
        )
    # Default → categorical bar (measure by dimension).
    return VizRecommendation(
        chart_type=ChartType.BAR, x_column=dim.column, y_column=measure.column,
        group_by=None, confidence=0.7, reason="measure by dimension → bar", priority=1,
    )


class InsertChartRequest(BaseModel):
    query: str = ""
    kpiName: str | None = None       # exact KPI name from the picker
    chartType: str | None = None     # exact catalog type from the picker (kpi_card/forecast/
                                      # table/line/area/bar/stacked_bar/pie/donut/…)
    dimensionName: str | None = None


# The chart shapes `_chart_widget` (semantic) / `compute_chart_data` (CSV) are actually built to
# render correctly for a single measure × single dimension "category → value(s)" query. An
# explicit pick within this set is honoured exactly; picks outside it (scatter/heatmap/treemap/
# radar/funnel — which need a fundamentally different data shape this insertion path doesn't
# build) fall back to the same trend/share/bar heuristic used when no type is given at all, so
# "Add" still always produces *a* widget (mission Step 7) rather than failing outright. See
# WIDGET_INSERTION_REPORT.md for the honest, full breakdown of what is/isn't literally honoured.
_SAFE_CHART_TYPES = {"line", "area", "bar", "stacked_bar", "pie", "donut"}


def _csv_forecast_widget(df, metadata, measure) -> dict[str, Any]:
    """Best-effort forecast widget for the CSV path — history-only (frontend forecasts live),
    matching `_forecast_widget`'s own "no shared server forecast" fallback shape exactly."""
    ts = getattr(metadata, "time_series", None)
    date_col = getattr(ts, "date_column", None) if ts is not None else None
    historical: list[float] = []
    labels: list[str] = []
    if date_col and date_col in df.columns and measure.column in df.columns:
        g = (df[[date_col, measure.column]].dropna()
             .groupby(date_col, as_index=False)[measure.column].sum()
             .sort_values(date_col))
        historical = [round(float(v), 2) for v in g[measure.column].tolist()]
        labels = [str(v) for v in g[date_col].tolist()]
    return {
        "id": f"forecast-add-{uuid.uuid4().hex[:8]}", "type": "forecast", "section": "analytics",
        "title": f"{measure.suggested_title} Forecast", "metric": measure.column,
        "model": "Mamba SSM", "forecastDays": 360, "confidenceInterval": True,
        "computedData": {"historical": historical, "forecast": [], "lower": [], "upper": [],
                         "labels": labels},
    }


def _csv_table_widget(df, metadata, measure, dim) -> dict[str, Any]:
    if dim is None or dim.column not in df.columns or measure.column not in df.columns:
        raise HTTPException(422, {"message": "No dimension available for a table."})
    g = (df[[dim.column, measure.column]].dropna()
         .groupby(dim.column, as_index=False)[measure.column].sum()
         .sort_values(measure.column, ascending=False).head(20))
    rows = [{dim.column: r[dim.column], measure.column: round(float(r[measure.column]), 2)}
            for _, r in g.iterrows()]
    return {
        "id": f"table-add-{uuid.uuid4().hex[:8]}", "type": "table", "section": "analytics",
        "title": f"{dim.column.replace('_', ' ').title()} by Performance",
        "columns": [dim.column, measure.column], "sortable": True,
        "pagination": True, "pageSize": 10,
        "computedData": {"rows": rows, "total": len(rows)},
    }


@router.post("/dashboard/{dashboard_id}/insert-chart", response_model=dict[str, Any])
async def insert_chart(
    dashboard_id: str,
    req: InsertChartRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    schema = _REGISTRY.get(dashboard_id)
    if schema is None:
        raise HTTPException(404, f"Dashboard '{dashboard_id}' not found.")
    source = await _resolve_dashboard_source(dashboard_id, schema, db)
    if source is None:
        raise HTTPException(400, "This dashboard predates data-backed insertion — regenerate it.")

    # KPI Card isn't a chart at all — route straight to the KPI path (same widget insert-kpi
    # would produce, so the picker's Chart tab can also be used to add a KPI Card entry).
    if req.chartType == "kpi_card":
        return await insert_kpi(dashboard_id, InsertKpiRequest(query=req.query, kpiName=req.kpiName), db)

    if isinstance(source, _SemanticSource):
        measures = list(source.model.all_measures())
        if not measures:
            raise HTTPException(422, {"message": "No numeric measures available to chart."})
        names = [m.name for m in measures]
        mname = req.kpiName if req.kpiName in names else _match_measure_name(
            req.query or req.kpiName or "", names)

        from semantic_cognition_adapter.selectors import primary_time_dimension
        time_dim = primary_time_dimension(source.model)
        dims = list(source.model.all_dimensions())
        logger.info("Widget factory input (Chart) for %s: kind=semantic name=%s requestedType=%s",
                   dashboard_id, mname, req.chartType)

        if req.chartType == "forecast":
            from query_dashboard.builder import _forecast_widget
            if not time_dim:
                raise HTTPException(422, {"message": "No time dimension available to forecast."})
            widget, n = _forecast_widget(source.config, f"forecast-add-{uuid.uuid4().hex[:8]}",
                                        mname, time_dim, "month")
            if n < 4:
                raise HTTPException(422, {"message": "Not enough history to forecast this measure."})
            return {"widget": widget, "layout": {"w": 6, "h": 4, "minW": 3, "minH": 3},
                    "matched": {"measure": mname, "dimension": time_dim, "chartType": "forecast"}}

        if req.chartType == "table":
            from query_dashboard.builder import _best_table_dimension, _table_widget
            if not dims:
                raise HTTPException(422, {"message": "No dimension available for a table."})
            dname = _best_table_dimension(source.model, [d.name for d in dims], time_dim)
            widget = _table_widget(source.config, dname, [mname])
            widget["id"] = f"table-add-{uuid.uuid4().hex[:8]}"
            return {"widget": widget, "layout": {"w": 6, "h": 4, "minW": 4, "minH": 3},
                    "matched": {"measure": mname, "dimension": dname, "chartType": "table"}}

        if not dims and not time_dim:
            raise HTTPException(422, {"message": "No dimension or time axis available to chart."})

        wants_type = req.chartType if req.chartType in _SAFE_CHART_TYPES else None
        low = (req.query or "").lower()
        wants_trend = wants_type in ("line", "area") or (not wants_type and any(w in low for w in _TREND_WORDS))
        wants_share = wants_type in ("pie", "donut") or (not wants_type and any(w in low for w in _SHARE_WORDS))

        if (wants_trend or (not wants_type and not dims)) and time_dim:
            chart_type, dname, is_time = (wants_type or "line"), time_dim, True
        else:
            dname = _match_dimension_name(req.dimensionName or req.query or "", dims)
            if dname is None:
                raise HTTPException(422, {"message": "No dimension or time axis available to chart."})
            is_time = False
            chart_type = wants_type or ("donut" if wants_share else "bar")

        from query_dashboard.builder import _chart_widget
        widget = _chart_widget(source.config, f"chart-add-{uuid.uuid4().hex[:8]}", mname, dname,
                               chart_type, is_time, "month")
        return {"widget": widget, "layout": {"w": 6, "h": 4, "minW": 3, "minH": 3},
                "matched": {"measure": mname, "dimension": dname, "chartType": chart_type}}

    # ── CSV path ──────────────────────────────────────────────────────────────────────
    df, metadata = source.df, source.metadata
    measures = list(metadata.measures)
    if not measures:
        raise HTTPException(422, {"message": "No numeric measures available to chart."})
    measure = next((m for m in measures if m.column == req.kpiName), None) if req.kpiName else None
    if measure is None:
        measure = _match_measure(req.query or req.kpiName or "", measures)
    logger.info("Widget factory input (Chart) for %s: kind=csv name=%s requestedType=%s",
               dashboard_id, measure.column, req.chartType)

    if req.chartType == "forecast":
        widget = _csv_forecast_widget(df, metadata, measure)
        return {"widget": widget, "layout": {"w": 6, "h": 4, "minW": 3, "minH": 3},
                "matched": {"measure": measure.suggested_title, "dimension": "time", "chartType": "forecast"}}
    if req.chartType == "table":
        dim = _match_dimension(req.dimensionName or req.query or "", list(metadata.dimensions))
        widget = _csv_table_widget(df, metadata, measure, dim)
        return {"widget": widget, "layout": {"w": 6, "h": 4, "minW": 4, "minH": 3},
                "matched": {"measure": measure.suggested_title, "dimension": getattr(dim, "column", ""),
                           "chartType": "table"}}

    if req.chartType in _SAFE_CHART_TYPES:
        dim = _match_dimension(req.dimensionName or req.query or "", list(metadata.dimensions))
        ts = metadata.time_series
        if req.chartType in ("line", "area") and ts and getattr(ts, "date_column", None):
            viz = VizRecommendation(chart_type=ChartType(req.chartType), x_column=ts.date_column,
                                    y_column=measure.column, group_by=None, confidence=0.9,
                                    reason="explicit picker selection", priority=1)
        elif dim is not None:
            viz = VizRecommendation(chart_type=ChartType(req.chartType), x_column=dim.column,
                                    y_column=measure.column, group_by=None, confidence=0.9,
                                    reason="explicit picker selection", priority=1)
        else:
            raise HTTPException(422, {"message": "No dimension or time axis available to chart."})
    else:
        viz = _plan_chart(req.query, measure, list(metadata.dimensions), metadata.time_series)

    computed = compute_chart_data(df, viz, metadata)
    if not (computed.series or computed.items):
        raise HTTPException(422, {"message": "Couldn't compute a chart for that request."})

    axis = viz.x_column or "category"
    y_label = measure.suggested_title
    x_label = axis.replace("_", " ").title()
    title = f"{y_label} Trend" if viz.chart_type == ChartType.LINE else f"{y_label} by {x_label}"

    smooth = viz.chart_type in (ChartType.LINE, ChartType.AREA)
    widget: dict[str, Any] = {
        "id": f"chart-add-{uuid.uuid4().hex[:8]}",
        "type": "chart",
        "section": "sales_section",
        "title": title,
        "chartType": viz.chart_type.value,
        "aggregation": "SUM",
        "style": {"showLegend": True, "smoothLines": smooth},
        "computedData": computed.to_dict(),
    }
    if viz.x_column:
        widget["xAxis"] = viz.x_column
    if viz.y_column:
        widget["yAxis"] = viz.y_column

    return {
        "widget": widget,
        "layout": {"w": 6, "h": 4, "minW": 3, "minH": 3},
        "matched": {"measure": measure.suggested_title, "dimension": x_label, "chartType": viz.chart_type.value},
    }


# ── Smart KPI & Chart Picker (UX Sprint) / KPI Picker Integration Fix ───────────
# The picker's KPI list is now sourced FIRST from the dashboard's own already-rendered widgets
# (schema-derived — the exact same registry the Dashboard itself renders from, per this
# mission's Step 10 architecture: Dataset → Canonical Analysis → Figure Registry → Semantic
# Registry → Dashboard → KPI Picker, never a second, independent Dataset → Picker path). The
# fuller measure catalogue (including KPIs not yet added as widgets) is layered on top as a
# best-effort ENRICHMENT via `_resolve_dashboard_source` — never required for correctness, and
# never allowed to hide a KPI the dashboard already proves exists. See KPI_PICKER_TRACE.md /
# CANONICAL_KPI_REGISTRY.md for the full trace and INTEGRATION_REPORT.md for why the OLD
# enrichment-only design could silently show "0 KPIs" while the dashboard rendered fine.

def _picker_adapter(model):
    try:
        from enterprise_knowledge.context import narrative_adapter_for
        columns = [m.name for m in model.all_measures()] + [d.name for d in model.all_dimensions()]
        tables = [e.name for e in model.entities]
        return narrative_adapter_for(columns, tables=tables, org="generic")
    except Exception:
        try:
            from enterprise_knowledge.context import disabled_adapter
            return disabled_adapter()
        except Exception:
            return None


def _kpi_aliases(name: str, adapter) -> list[str]:
    try:
        from business_plausibility.constraints import _concept_aliases, find_authored_kpi
        kpi = find_authored_kpi(name, adapter)
        if kpi is None:
            return []
        return list(_concept_aliases(kpi, adapter))
    except Exception:
        return []


def _kpi_from_widget(w: dict) -> dict[str, Any] | None:
    """One KPI row from an already-rendered dashboard widget — the canonical baseline."""
    if not isinstance(w, dict) or w.get("type") != "kpi":
        return None
    name = w.get("metric") or w.get("title")
    if not name:
        return None
    semantic_type = w.get("semanticType")
    if not semantic_type:
        from semantic_registry import classify_semantic_type
        semantic_type = classify_semantic_type(name, format_hint=w.get("format")).semantic_type.value
    return {"name": name, "semanticType": semantic_type, "unit": w.get("unit") or "", "aliases": []}


def _picker_baseline_from_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """CANONICAL, always-available source: the dashboard's OWN already-rendered KPI widgets.
    Guaranteed to match what's on screen because it IS what's on screen — reading `_REGISTRY`'s
    persisted schema never depends on re-resolving the dataset, so this can never silently come
    back empty while the dashboard itself has KPI cards."""
    kpis: dict[str, dict] = {}
    for w in schema.get("widgets") or []:
        row = _kpi_from_widget(w)
        if row is not None:
            kpis.setdefault(row["name"], row)
    filters = list(schema.get("filters") or []) + list((schema.get("filterSet") or {}).get("primary") or [])
    has_time = any(isinstance(f, dict) and f.get("type") == "date_range" for f in filters)
    has_cat = any(isinstance(f, dict) and f.get("type") in ("multiselect", "select") for f in filters)
    return {"kpis": kpis, "hasTimeDimension": has_time, "hasCategoricalDimension": has_cat}


def _picker_enrichment(source: "_SemanticSource | _CSVSource") -> dict[str, Any]:
    """Best-effort FULL measure catalogue (adds KPIs not yet on the dashboard as widgets) — never
    required; only ever adds MORE names on top of the guaranteed baseline above."""
    if isinstance(source, _SemanticSource):
        from semantic_cognition_adapter.selectors import primary_time_dimension
        from semantic_registry import build_semantic_registry
        adapter = _picker_adapter(source.model)
        registry = build_semantic_registry(source.model, source.catalog, adapter=adapter)
        kpis = []
        for m in source.model.all_measures():
            e = registry.get(m.name)
            if e is None:
                continue
            kpis.append({"name": m.name, "semanticType": e.classification.semantic_type.value,
                        "unit": e.render_rule.unit_label, "aliases": _kpi_aliases(m.name, adapter)})
        dims = list(source.model.all_dimensions())
        return {"kpis": kpis, "hasTimeDimension": primary_time_dimension(source.model) is not None,
                "hasCategoricalDimension": bool(dims)}

    from semantic_registry import classify_semantic_type
    kpis = []
    for m in source.metadata.measures:
        fmt = getattr(getattr(m, "format_hint", None), "value", None)
        c = classify_semantic_type(m.column, format_hint=fmt)
        kpis.append({"name": m.column, "semanticType": c.semantic_type.value, "unit": "", "aliases": []})
    ts = getattr(source.metadata, "time_series", None)
    dims = list(getattr(source.metadata, "dimensions", None) or [])
    return {"kpis": kpis, "hasTimeDimension": bool(ts and getattr(ts, "date_column", None)),
            "hasCategoricalDimension": bool(dims)}


@router.get("/dashboard/{dashboard_id}/picker", response_model=dict[str, Any])
async def dashboard_picker_options(
    dashboard_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """KPI Picker Integration Fix. Pure discovery + semantic classification — no ranking,
    forecasting, driver/risk/recommendation, or narrative computation runs here, and nothing is
    mutated. Chart types are a fixed, dataset-independent catalog supplied entirely by the
    frontend. Never returns an empty KPI list while the dashboard itself renders KPI widgets —
    see the module docstring above for the two-layer (canonical baseline + best-effort
    enrichment) design and why the old enrichment-only version could fail silently."""
    schema = _REGISTRY.get(dashboard_id)
    if schema is None:
        raise HTTPException(404, f"Dashboard '{dashboard_id}' not found.")

    rendered_kpi_count = sum(1 for w in (schema.get("widgets") or [])
                             if isinstance(w, dict) and w.get("type") == "kpi")

    baseline = _picker_baseline_from_schema(schema)
    by_name: dict[str, dict] = dict(baseline["kpis"])
    has_time, has_cat = baseline["hasTimeDimension"], baseline["hasCategoricalDimension"]

    registry_count: int | None = None
    try:
        source = await _resolve_dashboard_source(dashboard_id, schema, db)
        if source is not None:
            enrichment = _picker_enrichment(source)
            registry_count = len(enrichment["kpis"])
            for k in enrichment["kpis"]:
                by_name.setdefault(k["name"], k)
            has_time = has_time or enrichment["hasTimeDimension"]
            has_cat = has_cat or enrichment["hasCategoricalDimension"]
    except Exception as e:
        logger.warning("KPI picker enrichment unavailable for %s (falling back to the dashboard's "
                      "own rendered widgets only): %s", dashboard_id, e)

    kpis = sorted(by_name.values(), key=lambda k: k["name"])
    picker_count = len(kpis)
    if registry_count is not None and registry_count != picker_count:
        logger.warning("KPI picker count mismatch for %s: registryCount=%d pickerCount=%d "
                      "renderedKpiCount=%d", dashboard_id, registry_count, picker_count, rendered_kpi_count)
    logger.info("KPI picker diagnostics for %s: registryCount=%s pickerCount=%d renderedKpiCount=%d",
               dashboard_id, registry_count, picker_count, rendered_kpi_count)

    return {"kpis": kpis, "hasTimeDimension": has_time, "hasCategoricalDimension": has_cat,
            "kpiCount": picker_count}
