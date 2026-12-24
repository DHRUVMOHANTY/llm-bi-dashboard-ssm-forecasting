"""
Structural element edits (Phase 21, slice 3).

"add a chart of margin by region", "remove the cost KPI" — resolved deterministically
against the *effective* schema and applied as override ops (never mutating the base).
Adds reuse the existing query_dashboard widget builders, so a conversationally-added
chart is byte-identical to a generated one and metric-correct.
"""

from __future__ import annotations

import uuid

from runtime_query_engine import default_engine
from studio_overrides import OpKind, OverrideOp, effective_schema, persist_effective


def remove_element(session, artifact, action) -> str:
    eff = effective_schema(session, artifact)
    if eff is None:
        return "I can't find that artifact to edit."

    if artifact.kind == "dashboard":
        targets = _match_widgets(eff, action.element_type, action.focus_measures)
        if not targets:
            return "I couldn't find that element to remove — try naming the metric, e.g. 'remove the cost KPI'."
        for w in targets:
            session.overrides.setdefault(artifact.id, []).append(OverrideOp(
                kind=OpKind.REMOVE_WIDGET, target_id=w["id"],
                label=f"remove {w.get('title', w['id'])}"))
        persist_effective(session, artifact)
        return f"Removed {_names(targets)}."

    if artifact.kind == "presentation":
        targets = _match_slides(eff, action.element_type, action.focus_measures)
        if not targets:
            return "I couldn't find that slide — try 'remove the forecast slide'."
        for s in targets:
            session.overrides.setdefault(artifact.id, []).append(OverrideOp(
                kind=OpKind.REMOVE_SLIDE, target_id=s["id"],
                label=f"remove {s.get('type', 'slide')} slide"))
        persist_effective(session, artifact)
        return f"Removed the {', '.join(s.get('type', 'slide') for s in targets)} slide(s)."

    return "Editing memos isn't supported yet — try a dashboard or deck."


def _default_measure(session) -> str | None:
    """The strategic headline measure for this source (Revenue), via Metric Intelligence."""
    from metric_intelligence import build_metric_ranking
    from runtime_query_engine import default_engine
    try:
        b = default_engine.get_bundle(session.config)
        r = build_metric_ranking(b.model, b.catalog)
        strat = sorted((p for p in r.profiles if p.tier == 1),
                       key=lambda p: (-p.importance_score, p.name))
        if strat:
            return strat[0].name
    except Exception:
        pass
    return (session.measures[:1] or session.ratios[:1] or [None])[0]


def add_element(session, artifact, action) -> str:
    if artifact.kind != "dashboard":
        return "Adding elements to decks is coming next — for now try it on a dashboard, or remove a slide."

    from query_dashboard.builder import _chart_widget, _forecast_widget, _kpi_widget

    # Default to the strategic headline (Revenue) when no metric is named — same
    # metric-intelligence priority the dashboard uses, so "add forecast" never lands on
    # an operational measure like Unit Price (Phase 23 slice 6 uniformity).
    if action.focus_measures:
        measure = action.focus_measures
    else:
        d = _default_measure(session)
        measure = [d] if d else []
    if not measure:
        return "Tell me which metric to add, e.g. 'add a chart of margin by region'."
    mname = measure[0]
    cfg = session.config
    grain = session.working_plan.time_grain
    wid = f"added_{uuid.uuid4().hex[:6]}"

    if action.element_type == "forecast":
        if not session.time_dimension:
            return "This source has no time spine, so there's nothing to forecast along."
        widget, n = _forecast_widget(cfg, wid, mname, session.time_dimension, grain)
        if n < 4:
            return f"Not enough history to forecast {mname} (need at least 4 periods)."
        session.overrides.setdefault(artifact.id, []).append(OverrideOp(
            kind=OpKind.ADD_WIDGET, element=widget, label=f"add {widget['title']}"))
        persist_effective(session, artifact)
        return f"Added a Mamba SSM forecast of {mname}."

    if action.element_type == "kpi":
        bundle = default_engine.get_bundle(cfg)
        widget = _kpi_widget(cfg, wid, mname, bundle.catalog, session.time_dimension, grain, None)
    else:
        dname = (action.focus_dimensions[:1] or [None])[0]
        is_time = False
        if dname is None and session.time_dimension:
            dname, is_time = session.time_dimension, True
        elif dname is None and session.dimensions:
            dname = session.dimensions[0]
        if dname is None:
            return "I need a dimension or a time spine to chart that against."
        chart_type = "line" if is_time else "bar"
        widget = _chart_widget(cfg, wid, mname, dname, chart_type, is_time, grain)

    session.overrides.setdefault(artifact.id, []).append(OverrideOp(
        kind=OpKind.ADD_WIDGET, element=widget, label=f"add {widget.get('title', 'widget')}"))
    persist_effective(session, artifact)
    return f"Added {widget.get('title', 'a widget')}."


# ── matching ──────────────────────────────────────────────────────────────────────

def _match_widgets(eff, element_type, measures) -> list[dict]:
    widgets = eff.get("widgets", [])
    measures_low = [m.lower() for m in (measures or [])]
    out: list[dict] = []
    for w in widgets:
        t = w.get("type")
        if element_type in ("kpi", "chart", "table") and t != element_type:
            continue
        if measures_low:
            hay = f"{w.get('metric', '')} {w.get('yAxis', '')} {w.get('title', '')}".lower()
            if not any(m in hay for m in measures_low):
                continue
        out.append(w)
    return out


def _match_slides(eff, element_type, measures) -> list[dict]:
    slides = eff.get("slides", [])
    measures_low = [m.lower() for m in (measures or [])]
    out: list[dict] = []
    for s in slides:
        st = s.get("type")
        # don't let a vague remove nuke structural bookends
        if st in ("hero", "summary"):
            continue
        if element_type == "forecast" and st != "forecast":
            continue
        if element_type and element_type not in ("forecast",) and st != element_type and not measures_low:
            continue
        if measures_low:
            hay = f"{s.get('title', '')} {s.get('label', '')} {s.get('metric', '')}".lower()
            if not any(m in hay for m in measures_low):
                continue
        out.append(s)
    return out


def _names(widgets: list[dict]) -> str:
    return ", ".join(w.get("title", w["id"]) for w in widgets)
