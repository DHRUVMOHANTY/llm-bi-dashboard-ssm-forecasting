"""
Widget validation + repair (Phase 22, slice 3).

The gate between planning and rendering: a candidate (metric, dimension, widget type) is
validated for a valid fan-safe join path, a non-empty result, and metric + dimension
quality; failures are *repaired* (alternative dimension → alternative metric → alternative
chart) before being rejected. Only sound, high-quality widgets survive.

Connector-agnostic: structural checks use SemanticModel + RelationshipGraph + the metric's
AggregationPlan; the non-empty/result check runs through ``default_engine`` (which dispatches
to SQL or pandas), so the verdict is identical for CSV, SQLite, Postgres, Snowflake, …
"""

from __future__ import annotations

from data_connectors.models import ConnectionConfig
from metric_engine.models import MetricCatalog
from query_planner import OrderBy, QuerySpec, SortDir
from relationship_engine.models import Cardinality
from runtime_query_engine import default_engine
from semantic_model.models import Dimension, SemanticModel

from metric_intelligence.models import MetricRanking

from .dimension_quality import score_dimension, score_time_dimension
from .models import (
    QualityComponents,
    RepairKind,
    RepairStrategy,
    WidgetValidation,
)

# Quality gate thresholds (0–1).
_MIN_DIM_QUALITY = 0.30
_MIN_SCORE = 0.45
_FAN_SAFE = {Cardinality.MANY_TO_ONE, Cardinality.ONE_TO_ONE}


def validate_widget(
    *,
    config: ConnectionConfig,
    model: SemanticModel,
    catalog: MetricCatalog,
    graph,
    ranking: MetricRanking,
    metric: str,
    dimension: str | None,
    widget_type: str,
    chart_type: str | None = None,
    is_time: bool = False,
    time_grain: str = "month",
) -> WidgetValidation:
    """Validate one candidate widget; returns the verdict + component scores + issues."""
    issues: list[str] = []
    v = WidgetValidation(widget_type=widget_type, metric=metric, dimension=dimension,
                         chart_type=chart_type)

    metric_quality = ranking.score(metric) / 100.0
    metric_tables = _metric_tables(catalog, metric)
    if not metric_tables:
        issues.append("unknown metric")

    # ── dimension quality + join path ────────────────────────────────────────────
    dim_quality = 1.0
    join_confidence = 1.0
    fan_safe = True
    join_ok = True
    if dimension is not None:
        if is_time:
            dim_quality = score_time_dimension()
            dim_table = _time_table(model, dimension)
        else:
            dim = _find_dimension(model, dimension)
            if dim is None:
                issues.append("unknown dimension")
                dim_quality, dim_table = 0.0, None
            else:
                dim_quality = score_dimension(dim)
                dim_table = dim.ref.table
        if dim_quality < _MIN_DIM_QUALITY:
            issues.append("low dimension quality")

        join_confidence, fan_safe, join_path_ok = _join_assessment(graph, metric_tables, dim_table)
        join_ok = join_path_ok
        if not join_path_ok:
            issues.append("no join path")
        if not fan_safe:
            issues.append("fan-out risk")

    # ── non-empty / result quality (runs on whatever backend the connector uses) ──
    # Skip execution when the pairing is already structurally unsound — running a
    # no-join-path combo would force a cartesian product for nothing.
    result = (_run(config, _spec(metric, dimension, is_time, time_grain))
              if join_ok else None)
    row_count = result.row_count if result is not None else 0
    v.row_count = row_count
    result_quality = _result_quality(result, metric, dimension)
    if row_count == 0:
        issues.append("empty result")

    # ── combine ──────────────────────────────────────────────────────────────────
    if dimension is None:
        score = 0.55 * metric_quality + 0.45 * result_quality
    else:
        score = (0.30 * metric_quality + 0.30 * dim_quality
                 + 0.15 * join_confidence + 0.25 * result_quality)

    v.components = QualityComponents(
        metric_quality=round(metric_quality, 3), dimension_quality=round(dim_quality, 3),
        join_confidence=round(join_confidence, 3), result_quality=round(result_quality, 3))
    v.score = round(score, 3)
    v.issues = issues
    v.valid = (
        row_count > 0
        and "no join path" not in issues
        and fan_safe
        and (dimension is None or dim_quality >= _MIN_DIM_QUALITY)
        and score >= _MIN_SCORE
    )
    return v


def repair_widget(
    *,
    config, model, catalog, graph, ranking,
    metric: str, dimension: str | None, widget_type: str, chart_type: str | None,
    is_time: bool, time_grain: str,
    dim_candidates: list[str], metric_candidates: list[str], time_dim: str | None,
) -> WidgetValidation | None:
    """Try alternatives before giving up: better dimension → next metric → other chart."""
    # 1) Alternative dimension (same metric) — a higher-quality, reachable slice-by.
    for alt in dim_candidates:
        if alt == dimension:
            continue
        cand = validate_widget(config=config, model=model, catalog=catalog, graph=graph,
                               ranking=ranking, metric=metric, dimension=alt,
                               widget_type=widget_type, chart_type=chart_type,
                               is_time=(alt == time_dim), time_grain=time_grain)
        if cand.valid:
            cand.repair = RepairStrategy(kind=RepairKind.ALT_DIMENSION, metric=metric,
                                         dimension=alt, chart_type=chart_type,
                                         reason=f"swapped to higher-quality dimension '{alt}'")
            return cand

    # 2) Alternative metric (same dimension) — the next-ranked measure.
    for alt in metric_candidates:
        if alt == metric:
            continue
        cand = validate_widget(config=config, model=model, catalog=catalog, graph=graph,
                               ranking=ranking, metric=alt, dimension=dimension,
                               widget_type=widget_type, chart_type=chart_type,
                               is_time=is_time, time_grain=time_grain)
        if cand.valid:
            cand.repair = RepairStrategy(kind=RepairKind.ALT_METRIC, metric=alt,
                                         dimension=dimension, chart_type=chart_type,
                                         reason=f"swapped to higher-ranked metric '{alt}'")
            return cand

    # 3) Alternative chart (same data, a type that fits a single-row / sparse shape).
    if widget_type == "chart" and chart_type != "bar" and dimension is not None:
        cand = validate_widget(config=config, model=model, catalog=catalog, graph=graph,
                               ranking=ranking, metric=metric, dimension=dimension,
                               widget_type=widget_type, chart_type="bar",
                               is_time=is_time, time_grain=time_grain)
        if cand.valid:
            cand.repair = RepairStrategy(kind=RepairKind.ALT_CHART, metric=metric,
                                         dimension=dimension, chart_type="bar",
                                         reason="switched chart type to fit the data shape")
            return cand
    return None


# ── helpers ───────────────────────────────────────────────────────────────────────

def dimension_quality_of(model: SemanticModel, name: str, time_dim: str | None) -> float:
    if name == time_dim:
        return score_time_dimension()
    dim = _find_dimension(model, name)
    return score_dimension(dim) if dim else 0.0


def _spec(metric, dimension, is_time, grain) -> QuerySpec:
    if dimension is None:
        return QuerySpec(measures=[metric])
    if is_time:
        return QuerySpec(measures=[metric], dimensions=[dimension], time_grain=grain,
                         order_by=[OrderBy(field=dimension, direction=SortDir.ASC)])
    return QuerySpec(measures=[metric], dimensions=[dimension],
                     order_by=[OrderBy(field=metric, direction=SortDir.DESC)], limit=12)


def _run(config, spec):
    try:
        return default_engine.run(config, spec)
    except Exception:
        return None


def _metric_tables(catalog: MetricCatalog, metric: str) -> set[str]:
    d = catalog.get(metric)
    return d.plan.tables() if d else set()


def _find_dimension(model: SemanticModel, name: str) -> Dimension | None:
    for d in model.all_dimensions():
        if d.name == name:
            return d
    return None


def _time_table(model: SemanticModel, time_dim_name: str) -> str | None:
    for e in model.entities:
        if e.time_dimension and e.time_dimension.name == time_dim_name:
            return e.table
    return None


def _join_assessment(graph, metric_tables: set[str], dim_table: str | None):
    """Return (join_confidence, fan_safe, join_ok)."""
    if dim_table is None:
        return 0.0, True, False
    if dim_table in metric_tables:
        return 1.0, True, True                 # same physical table — no join needed
    for base in sorted(metric_tables):
        path = graph.join_path(base, dim_table)
        if path is None:
            continue
        fan_safe = all(step.cardinality in _FAN_SAFE for step in path)
        return (1.0 if fan_safe else 0.4), fan_safe, True
    return 0.0, True, False


def _result_quality(result, metric: str, dimension: str | None) -> float:
    if result is None or result.row_count == 0:
        return 0.0
    rows = result.rows
    if all(r.get(metric) is None for r in rows):
        return 0.0
    if dimension is None:
        return 1.0
    if result.row_count == 1:
        return 0.4                              # a single slice is a weak breakdown
    if result.row_count > 200:
        return 0.7                              # too granular to read at a glance
    return 1.0
