"""
Query-driven dashboard generation (Phase 20.5, slice 2).

``build_query_dashboard(config)`` produces the existing DashboardSchema from the
semantic runtime — KPIs, charts, insights, and a table all backed by real semantic
queries (metric-correct, cache-aware) instead of a raw CSV frame.
"""

from .builder import build_query_dashboard

__all__ = ["build_query_dashboard"]
