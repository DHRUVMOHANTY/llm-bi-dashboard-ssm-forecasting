"""
The runtime query engine (Phase 20, slice 7) — the single orchestrator that turns a
QuerySpec into a shaped, cached :class:`QueryResult`.

Flow:  config ─▶ (cached) model bundle ─▶ plan ─▶ (cached) result
                   │                              │
                   └ introspect+discover+         └ SQL execute (warehouses) OR
                     relationships+model+catalog    pandas execute (files)

Two cache layers make it responsive under enterprise data: the **model bundle** cache
skips the whole introspection/modeling pipeline on repeat sources, and the **query**
cache skips execution for repeated specs. Both are content-keyed, so correctness is
preserved (editing a file or changing the spec misses the cache automatically).
"""

from __future__ import annotations

import time

from analytics_cache import default_cache, model_signature, query_signature
from data_connectors import get_connector
from data_connectors.models import FILE_SOURCE_KINDS, ConnectionConfig
from metric_engine import build_metric_catalog
from query_planner import QuerySpec, compile_select, plan_query
from query_planner.models import PlanValidationError, QueryPlan
from relationship_engine import build_relationship_graph
from schema_discovery import discover_source
from semantic_model import build_semantic_model, drop_views

from .models import ModelBundle, QueryResult, ResultColumn
from .pandas_runtime import execute_on_dataframe


def _ensure_sqlite_join_indexes(config: ConnectionConfig, model) -> None:
    """Create an index on every join-key column (both sides of each relationship) for a SQLite
    file source. Cross-table breakdowns join the fact (112k rows) out to dimension tables; without
    an index on the join columns SQLite full-scans each one (Olist package: 99s → ~16s with them).

    Safe by construction: indexes never change results (correctness-neutral); ``IF NOT EXISTS`` makes
    it idempotent and a one-time cost (they persist in the file); gated to SQLite only (never touches
    a user's Postgres/warehouse); any error (read-only file, lock, permissions) is swallowed so a
    failure to optimize never blocks analysis. Index names are prefixed ``ix_aibi_`` to stay clearly
    ours and avoid collisions.
    """
    from data_connectors.models import SourceKind
    if config.kind is not SourceKind.SQLITE:
        return
    db = config.database or config.file_path
    if not db:
        return
    name_to_table = {e.name: e.table for e in model.entities}
    pairs: set[tuple[str, str]] = set()
    for r in model.relationships:
        for ent, col in ((r.from_entity, r.from_column), (r.to_entity, r.to_column)):
            tbl = name_to_table.get(ent)
            if tbl and col:
                pairs.add((tbl, col))
    if not pairs:
        return
    try:
        import sqlite3
        con = sqlite3.connect(db, timeout=2.0)
        try:
            cur = con.cursor()
            for tbl, col in pairs:
                ix = f"ix_aibi_{tbl}_{col}"
                cur.execute(f'CREATE INDEX IF NOT EXISTS "{ix}" ON "{tbl}"("{col}")')
            con.commit()
        finally:
            con.close()
    except Exception:
        pass  # read-only / locked / permissions → optimization skipped, analysis proceeds


class RuntimeQueryEngine:
    """Stateless orchestrator over a shared analytics cache."""

    def __init__(self, cache=None):
        self.cache = cache or default_cache

    # ── semantic model bundle (cached) ───────────────────────────────────────────

    def get_bundle(self, config: ConnectionConfig) -> ModelBundle:
        key = model_signature(config)
        cached = self.cache.get_model(key)
        if cached is not None:
            return cached

        with get_connector(config) as conn:
            source = conn.introspect()
        profiles = discover_source(source)
        # Model base tables only — SQL views duplicate measures and cause cartesian joins.
        source, profiles = drop_views(source, profiles)
        graph = build_relationship_graph(source, profiles)
        model = build_semantic_model(source, profiles, graph)
        catalog = build_metric_catalog(model)
        # Phase 44G: for a SQLite FILE we own, index the join keys so cross-table breakdowns
        # (the depth 44F unlocked) don't full-scan. One-time, idempotent, correctness-neutral.
        _ensure_sqlite_join_indexes(config, model)
        bundle = ModelBundle(source=source, model=model, catalog=catalog, graph=graph)
        self.cache.put_model(key, bundle)
        return bundle

    # ── query (cached) ────────────────────────────────────────────────────────────

    def run(self, config: ConnectionConfig, spec: QuerySpec, use_cache: bool = True) -> QueryResult:
        t0 = time.perf_counter()
        bundle = self.get_bundle(config)
        plan = plan_query(spec, bundle.model, bundle.catalog, bundle.graph)

        # Fan-trap guarantee: never execute a plan that would inflate an additive measure.
        # An unrepairable fan-out is rejected here so no incorrect number ever renders.
        if not plan.fan_safe:
            reason = (plan.fan_assessment or {}).get("detail", "fan-out would double-count")
            raise PlanValidationError([f"fan-trap rejected: {reason}"])

        qkey = query_signature(model_signature(config), spec)
        if use_cache:
            hit = self.cache.get_query(qkey)
            if hit is not None:
                return hit.model_copy(update={"cache_hit": True})

        rows, sql = self._execute(config, plan)
        result = QueryResult(
            columns=self._columns(plan),
            rows=rows,
            row_count=len(rows),
            sql=sql,
            warnings=plan.warnings,
            timing_ms=round((time.perf_counter() - t0) * 1000, 2),
            cache_hit=False,
            fan_assessment=plan.fan_assessment,
        )
        self.cache.put_query(qkey, result)
        return result

    def plan_only(self, config: ConnectionConfig, spec: QuerySpec) -> QueryPlan:
        bundle = self.get_bundle(config)
        return plan_query(spec, bundle.model, bundle.catalog, bundle.graph)

    # ── execution backends ────────────────────────────────────────────────────────

    def _execute(self, config: ConnectionConfig, plan: QueryPlan):
        if config.kind in FILE_SOURCE_KINDS:
            with get_connector(config) as conn:
                df = conn.load_table(plan.base_table)  # type: ignore[attr-defined]
            return execute_on_dataframe(plan, df), None
        with get_connector(config) as conn:
            stmt = compile_select(plan, dialect=conn.dialect_name())
            rows = conn.run_query(stmt)
            return rows, _render_sql(stmt)

    def _columns(self, plan: QueryPlan) -> list[ResultColumn]:
        cols = [
            ResultColumn(name=d.name, role="dimension",
                         format_hint="date" if d.is_time else "text")
            for d in plan.dimensions
        ]
        cols += [
            ResultColumn(name=m.name, role="measure", format_hint=m.format_hint)
            for m in plan.measures
        ]
        return cols


def _render_sql(stmt) -> str:
    try:
        return str(stmt.compile(compile_kwargs={"literal_binds": True}))
    except Exception:
        return str(stmt)


# Process-wide engine (shares the default cache).
default_engine = RuntimeQueryEngine()
