"""
QuerySpec validation — the gate that makes the planner safe.

Every name in the spec must resolve to something in the semantic model / metric
catalog; every filter must point at a real dimension; the grain must be known. If
anything is off we raise :class:`PlanValidationError` with *all* problems at once
(better DX than failing on the first). Because only model-resolved names survive
this gate, nothing the caller types reaches SQL as an identifier.
"""

from __future__ import annotations

from metric_engine.models import MetricCatalog
from semantic_model.models import SemanticModel

from .models import PlanValidationError, QuerySpec

_VALID_GRAINS = {"day", "week", "month", "quarter", "year"}


def validate_spec(spec: QuerySpec, model: SemanticModel, catalog: MetricCatalog) -> None:
    errors: list[str] = []

    if not spec.measures and not spec.dimensions:
        errors.append("query must request at least one measure or dimension")

    metric_names = set(catalog.names())
    for m in spec.measures:
        if m not in metric_names:
            errors.append(f"unknown measure {m!r} (available: {sorted(metric_names)})")

    dim_names = _dimension_names(model)
    for d in spec.dimensions:
        if d not in dim_names:
            errors.append(f"unknown dimension {d!r}")

    filterable = dim_names
    for f in spec.filters:
        if f.field not in filterable:
            errors.append(f"filter references unknown field {f.field!r}")
        if f.op.value in ("in", "not_in") and not isinstance(f.value, (list, tuple)):
            errors.append(f"filter on {f.field!r} with op {f.op.value} needs a list value")
        if f.op.value == "between" and (not isinstance(f.value, (list, tuple)) or len(f.value) != 2):
            errors.append(f"filter on {f.field!r} with op 'between' needs a 2-item list")

    requestable = set(spec.measures) | set(spec.dimensions)
    for o in spec.order_by:
        if o.field not in requestable:
            errors.append(f"order_by {o.field!r} is not a requested measure/dimension")

    if spec.time_grain and spec.time_grain not in _VALID_GRAINS:
        errors.append(f"unknown time_grain {spec.time_grain!r} (use {sorted(_VALID_GRAINS)})")

    if spec.limit is not None and spec.limit <= 0:
        errors.append("limit must be a positive integer")

    if errors:
        raise PlanValidationError(errors)


def _dimension_names(model: SemanticModel) -> set[str]:
    names = {d.name for d in model.all_dimensions()}
    names |= {td.name for td in model.all_time_dimensions()}   # all role-playing dates
    return names
