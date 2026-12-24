"""
Safe query planner (Phase 20, slice 6).

``plan_query`` validates a :class:`QuerySpec` against the semantic model and produces
a join-resolved :class:`QueryPlan`; ``compile_select`` turns that into a parameterized
SQLAlchemy statement. No free-text or LLM-authored SQL ever reaches the database — the
semantic model is the allow-list.
"""

from .compiler import compile_select
from .models import (
    Filter,
    FilterOp,
    OrderBy,
    PlanValidationError,
    QueryPlan,
    QuerySpec,
    SortDir,
)
from .planner import plan_query
from .validator import validate_spec

__all__ = [
    "plan_query",
    "compile_select",
    "validate_spec",
    "QuerySpec",
    "QueryPlan",
    "Filter",
    "FilterOp",
    "OrderBy",
    "SortDir",
    "PlanValidationError",
]
