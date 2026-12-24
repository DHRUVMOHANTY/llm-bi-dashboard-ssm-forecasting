"""
Validated chart planning (Phase 22, slice 3).

``plan_validated_charts`` turns a desired set of (metric, dimension) chart intents into a
*validated, repaired* spec list the dashboard builder can render directly, plus a
:class:`ValidationReport` for explainability. Every surviving spec has a sound fan-safe
join and a non-empty, business-relevant result; weak ones are repaired or dropped.
"""

from __future__ import annotations

from .models import ValidationReport
from .validator import dimension_quality_of, repair_widget, validate_widget


def plan_validated_charts(
    *,
    config, model, catalog, graph, ranking,
    measures: list[str], dimensions: list[str], time_dim: str | None,
    cap: int, time_grain: str = "month",
) -> tuple[list[tuple[str, str, str, bool]], ValidationReport]:
    """Return (specs, report) where each spec is (metric, dimension, chart_type, is_time)."""
    report = ValidationReport()
    # Respect the incoming dimension order (a prompt focus like "by segment" leads), but
    # filter out dimensions that don't clear the quality floor. Quality only re-ranks the
    # *repair* candidates, never overrides an explicit, acceptable focus dimension.
    _FLOOR = 0.30
    usable = [d for d in dimensions if dimension_quality_of(model, d, time_dim) >= _FLOOR] or dimensions
    ranked_dims = sorted(dimensions, key=lambda d: -dimension_quality_of(model, d, time_dim))
    metric_candidates = measures  # already importance-ranked (Slice 2)

    specs: list[tuple[str, str, str, bool]] = []
    seen: set[tuple[str, str]] = set()

    def consider(metric: str, dimension: str, chart_type: str, is_time: bool) -> None:
        if metric is None or dimension is None or (metric, dimension) in seen:
            return
        v = validate_widget(config=config, model=model, catalog=catalog, graph=graph,
                            ranking=ranking, metric=metric, dimension=dimension,
                            widget_type="chart", chart_type=chart_type, is_time=is_time,
                            time_grain=time_grain)
        if v.valid:
            report.accepted.append(v)
            specs.append((metric, dimension, chart_type, is_time))
            seen.add((metric, dimension))
            return
        # Repair before reject.
        rep = repair_widget(config=config, model=model, catalog=catalog, graph=graph,
                            ranking=ranking, metric=metric, dimension=dimension,
                            widget_type="chart", chart_type=chart_type, is_time=is_time,
                            time_grain=time_grain, dim_candidates=ranked_dims,
                            metric_candidates=metric_candidates, time_dim=time_dim)
        if rep is not None and rep.valid and (rep.metric, rep.dimension) not in seen:
            report.repaired.append(rep)
            specs.append((rep.metric, rep.dimension, rep.chart_type or chart_type,
                          rep.dimension == time_dim))
            seen.add((rep.metric, rep.dimension))
        else:
            report.rejected.append(v)

    m0 = measures[0] if measures else None
    m1 = measures[1] if len(measures) > 1 else None

    if m0 and time_dim:
        consider(m0, time_dim, "line", True)            # headline trend
    if m0 and usable:
        consider(m0, usable[0], "bar", False)           # headline metric × focus/primary dim
    if m1 and usable:
        consider(m1, usable[0], "bar", False)           # secondary metric × same dim
    if m0 and len(usable) > 1:
        consider(m0, usable[1], "bar", False)           # second breakdown

    return specs[:cap], report
