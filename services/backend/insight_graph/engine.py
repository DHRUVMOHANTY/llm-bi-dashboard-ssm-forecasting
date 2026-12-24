"""
Phase 31 S4 — InsightGraph assembly.
Phase 32 — Strategic Intelligence Layer wired in.
Phase 33 — Trust & Data Quality Layer wired in.

Builds the ONE authoritative narrative structure from an AnalyticsBundle. Pure interpretation —
no new analytics. Every surface (dashboard, presentation, memo, chat) consumes the graph, so the
reasoning happens once and is identical everywhere.

Phase 32 additions (after base graph is assembled):
  1. Extract dependencies from existing risks/drivers/relationships
  2. Classify driver durability
  3. Escalate compound risks (dependency + forecast → compound)
  4. Score every risk by strategic importance (not metric magnitude)
  5. Re-sort risks: compound first, then by strategic_score descending
  6. Build the Decision Required block
  7. Rebuild the executive narrative with dependency-led framing

Phase 33 additions (Trust & Data Quality):
  8. Entity quality gate: null-like driver_ref values rejected before reaching the graph
  9. Technical column filter: columns like Milliseconds never reach drivers/risks
  10. Archetype calibration: z-score check overrides naive archetype on flat datasets
  11. Contradiction detector: post-build scan; graph.trust_report attached
"""
from __future__ import annotations

from .audit import classify_depth
from .models import InsightGraph
from .opportunities import build_opportunities
from .relationships import build_relationships
from .signals import build_business_signals
from .summary import build_executive_narrative


def build_insight_graph(bundle, ranking=None) -> InsightGraph:
    if bundle is None:
        return InsightGraph()

    signals = build_business_signals(bundle, ranking)
    relationships = build_relationships(bundle, ranking)
    # Phase 33.5: filter technical metadata columns before building driver/risk views
    drivers = [_driver_view(d) for d in (getattr(bundle, "drivers", None) or [])
               if not _is_technical_driver(d)]
    risks = [_risk_view(r) for r in (getattr(bundle, "risks", None) or [])
             if not _is_null_entity_risk(r)]
    recommendations = [_rec_view(r) for r in (getattr(bundle, "recommendations_v2", None) or [])]
    forecasts = _forecast_views(bundle)
    opportunities = build_opportunities(bundle, relationships)
    archetype = getattr(bundle, "archetype_id", "steady_state")

    # Phase 33.6: calibrate archetype via z-score before it reaches the narrative
    archetype = _calibrate_archetype(archetype, bundle)

    # ── Phase 32: Strategic Intelligence Layer ────────────────────────────────────
    dependencies, compound_risks, durability, all_risks, decision = _apply_strategic_layer(
        bundle=bundle,
        relationships=relationships,
        signals=signals,
        risks=risks,
        drivers=drivers,
        recommendations=recommendations,
        forecasts=forecasts,
        archetype=archetype,
    )

    narrative = build_executive_narrative(
        signals=signals, relationships=relationships, drivers=drivers, risks=all_risks,
        opportunities=opportunities, recommendations=recommendations, forecasts=forecasts,
        archetype=archetype, dependencies=dependencies, compound_risks=compound_risks)

    graph = InsightGraph(
        observations=signals, relationships=relationships, drivers=drivers, risks=all_risks,
        opportunities=opportunities, forecasts=forecasts, recommendations=recommendations,
        executive_narrative=narrative, archetype=archetype,
        # Phase 32 fields
        dependencies=dependencies, compound_risks=compound_risks,
        driver_durability=durability, decision=decision)
    graph.depth = classify_depth(graph)

    # Phase 33.9: post-build contradiction scan (non-blocking — attaches report to graph)
    _attach_trust_report(graph)

    return graph


def _apply_strategic_layer(*, bundle, relationships, signals, risks, drivers,
                           recommendations, forecasts, archetype):
    """
    Run the Phase 32 strategic intelligence pipeline.

    Returns (dependencies, compound_risks, durability, all_risks, decision)
    where all_risks = compound_risks_dicts + base_risks, sorted by strategic_score.
    """
    try:
        from strategic_intelligence import (
            extract_dependencies, classify_all_drivers, escalate_risks, build_decision,
            score_risk,
        )
    except ImportError:
        # Strategic layer not available — degrade gracefully (tests without it pass unchanged)
        return [], [], [], risks, None

    # 1 — extract dependencies from bundle + relationship observations
    deps = extract_dependencies(bundle, relationships)
    dep_dicts = [d.to_dict() for d in deps]

    # 2 — classify driver durability
    dur = classify_all_drivers(bundle, signals=signals)
    dur_dicts = [d.to_dict() for d in dur]

    # 3 — escalate to compound risks
    compound = escalate_risks(bundle, deps)
    compound_dicts = [c.to_dict() for c in compound]

    # 4 — score base risks by strategic importance
    rec_metric_map = {_g(r, "metric"): _g(r, "urgency") for r in recommendations}
    forecasts_dict = {}
    for fo in forecasts:
        m = _g(fo, "metric") or _g(fo, "measure")
        if m:
            proj = _g(fo, "projectedGrowth") or _g(fo, "projected_growth_pct")
            forecasts_dict[m] = proj

    def _score_and_attach(risk_view: dict) -> dict:
        metric = _g(risk_view, "metric")
        urgency = rec_metric_map.get(metric)
        has_rec = metric in rec_metric_map
        fc = forecasts_dict.get(metric)
        has_dep = any(d["metric"] == metric for d in dep_dicts)
        ss = score_risk(risk_view, has_dep_link=has_dep, has_rec=has_rec,
                        urgency=urgency, forecast_growth=fc)
        return {**risk_view, "strategicScore": ss.to_dict()}

    scored_base = [_score_and_attach(r) for r in risks]

    # 5 — compound risks are pre-scored by type in score_risk; attach score to their dicts
    def _score_compound(cd: dict) -> dict:
        sev = float(cd.get("severity") or 0.6)
        conf = float(cd.get("confidence") or 0.7)
        ss = score_risk(cd, has_dep_link=True, has_rec=False, urgency="high",
                        forecast_growth=None)
        return {**cd, "strategicScore": ss.to_dict()}

    scored_compound = [_score_compound(cd) for cd in compound_dicts]

    # 6 — merge and sort: compound first (they're always higher-scoring), then base by score
    def _total(r: dict) -> float:
        ss = r.get("strategicScore") or {}
        return float(ss.get("total") or 0.0)

    all_risks = sorted(scored_compound, key=lambda r: -_total(r)) + \
                sorted(scored_base, key=lambda r: -_total(r))

    # 7 — build the Decision Required block
    # SimpleNamespace avoids the Python class-body closure gotcha (class bodies don't
    # close over enclosing function locals the way function bodies do).
    from types import SimpleNamespace as _NS
    _proxy = _NS(compound_risks=scored_compound, risks=all_risks, dependencies=dep_dicts,
                 recommendations=recommendations, forecasts=forecasts, archetype=archetype)
    decision_obj = build_decision(_proxy)
    decision_dict = decision_obj.to_dict() if decision_obj else None

    return dep_dicts, scored_compound, dur_dicts, all_risks, decision_dict


# ── re-stated views (no new analytics — read the bundle) ──────────────────────────

def _driver_view(d) -> dict:
    return {"metric": _g(d, "metric"), "type": _g(d, "driver_type"),
            "dimensionValue": _g(d, "dimension_value"), "contributionPct": _g(d, "contribution_pct"),
            "explanation": _g(d, "explanation"), "confidence": _g(d, "confidence")}


def _risk_view(r) -> dict:
    return {"title": _g(r, "title"), "type": _g(r, "type"), "severity": _g(r, "severity_label"),
            "impact": _g(r, "impact"), "timeframe": _g(r, "timeframe"), "confidence": _g(r, "confidence"),
            "metric": _g(r, "metric"), "driver_ref": _g(r, "driver_ref")}


def _rec_view(r) -> dict:
    return {"title": _g(r, "title"), "action": _g(r, "action"), "rationale": _g(r, "rationale"),
            "expectedImpact": _g(r, "expected_impact"), "urgency": _g(r, "urgency"),
            "confidence": _g(r, "confidence"), "type": _g(r, "type"), "metric": _g(r, "metric"),
            "supportingDrivers": list(_g(r, "supporting_drivers") or []),
            "supportingRisks": list(_g(r, "supporting_risks") or []),
            "supportingForecasts": list(_g(r, "supporting_forecasts") or [])}


def _forecast_views(bundle) -> list[dict]:
    """The lead forecast outlook(s), led by implication — reuses the decision-layer projection."""
    try:
        from decision_layer.engine import _forecast_outlook, _lead_metric
        figures = getattr(bundle, "figures", None)
        forecasts = getattr(bundle, "forecasts", None) or {}
        lead = _lead_metric(figures, getattr(bundle, "drivers", []), getattr(bundle, "risks", []), None)
        out = _forecast_outlook(lead, figures, forecasts)
        return [out] if out else []
    except Exception:
        return []


def _g(obj, attr):
    if isinstance(obj, dict):
        return obj.get(attr)
    return getattr(obj, attr, None)


# ── Phase 33 trust layer helpers ──────────────────────────────────────────────────

def _is_null_entity_risk(r) -> bool:
    """Phase 33.1: return True if the risk's driver_ref is null-like → reject the risk."""
    try:
        from trust_layer.entity_quality import validate_driver_ref
        driver_ref = _g(r, "driver_ref") or _g(r, "dimension_value")
        if driver_ref is None:
            return False  # no ref = concentration risk on metric itself = keep
        return not validate_driver_ref(driver_ref)
    except ImportError:
        return False


def _is_technical_driver(d) -> bool:
    """Phase 33.5: return True if the driver's metric/column is a technical metadata column."""
    try:
        from trust_layer.column_role_filter import is_technical_column
        metric = _g(d, "metric") or ""
        dim_val = _g(d, "dimension_value") or ""
        return is_technical_column(metric) or is_technical_column(dim_val)
    except ImportError:
        return False


def _calibrate_archetype(proposed: str, bundle) -> str:
    """Phase 33.6: apply z-score calibration to archetype selection."""
    try:
        from trust_layer.archetype_validator import calibrate_from_bundle
        cal = calibrate_from_bundle(proposed, bundle)
        return cal.calibrated_archetype
    except ImportError:
        return proposed
    except Exception:
        return proposed


def _attach_trust_report(graph: InsightGraph) -> None:
    """Phase 33.9: run contradiction detector and attach report to graph as dict."""
    try:
        from trust_layer.contradiction_detector import detect_contradictions
        report = detect_contradictions(graph, memo=None)
        # Store as a plain dict so the graph model stays schema-compatible
        object.__setattr__(graph, "_trust_report", report.to_dict())
    except ImportError:
        pass
    except Exception:
        pass
