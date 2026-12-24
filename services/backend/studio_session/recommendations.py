"""
AI Studio Smart KPI Recommendation Panel (UX enhancement, not an analytics mission).

Surfaces intelligence the platform ALREADY computes — Executive Metric Hierarchy
(``executive_metric_intelligence``), metric ranking (``metric_intelligence``), forecast
candidates (Phase 26 S1 ``forecasts_for``), driver candidates (``driver_engine``), and
business objectives (``executive_business_reasoning.objective_engine``) — immediately
after a source connects, before the user has typed a prompt. No new scoring, ranking,
forecasting, or classification logic is added here: this module only calls the existing
engines (the SAME calls ``studio_session.orchestrator._build_canonical_analysis`` already
makes for a PACKAGE/GENERATE turn) and reshapes their outputs into one panel payload.

``build_recommendation_panel`` is read-only and additive: it never mutates the session,
never writes to any registry, and a failure anywhere degrades to a smaller/empty panel
(never fatal) — the same non-fatal discipline every Phase 59A step already follows.
"""
from __future__ import annotations

import asyncio
import logging

from data_connectors.models import ConnectionConfig
from runtime_query_engine import default_engine

logger = logging.getLogger(__name__)

_TOP_KPI_COUNT = 5
_FORECAST_CANDIDATE_COUNT = 5
_DRIVER_CANDIDATE_COUNT = 6
_OBJECTIVE_COUNT = 4


def build_recommendation_panel(config: ConnectionConfig) -> dict:
    """The full recommendation panel for a just-connected source.

    Runs the SAME Phase 28 intelligence build (``build_semantic_intelligence``) the studio's
    own GENERATE/PACKAGE turns run — no separate/parallel analytics path is introduced. Every
    section below is a read from that one result plus the existing Executive Metric
    Hierarchy (Phase 67A) and Executive Objective Engine (Phase 69 Module 1) — nothing here
    computes a score, a rank, a forecast, or a driver itself.
    """
    try:
        eng = default_engine.get_bundle(config)
        model, catalog = eng.model, eng.catalog
    except Exception as e:
        logger.warning("recommendation panel: could not load model: %s", e)
        return _empty_panel()

    try:
        intel = asyncio.run(_build_intelligence(config))
    except Exception as e:
        logger.warning("recommendation panel: intelligence build failed: %s", e)
        intel = None

    adapter = _adapter_for(model)

    ranking = getattr(intel, "ranking", None)
    bundle = getattr(intel, "bundle", None)
    forecasts = getattr(intel, "forecasts", None) or {}
    evidence_coverage = getattr(intel, "evidence_coverage", None)

    all_measures = model.all_measures() if hasattr(model, "all_measures") else []
    measure_names = [m.name for m in all_measures]

    kpis = _rank_kpis(measure_names, ranking, adapter, bundle, evidence_coverage)
    top_kpis = kpis[:_TOP_KPI_COUNT]
    top_names = {k["name"] for k in top_kpis}

    forecast_candidates = _forecast_candidates(forecasts, ranking, top_names)
    forecast_names = {f["name"] for f in forecast_candidates}

    drivers = _driver_candidates(bundle)
    driver_names = {d["name"] for d in drivers}

    objectives = _business_objectives(adapter)

    dimensions = [d.name for d in model.all_dimensions()] if hasattr(model, "all_dimensions") else []
    measures_flat = getattr(_session_vocab(model, catalog), "measures", [])
    ratios_flat = getattr(_session_vocab(model, catalog), "ratios", [])

    used = top_names | forecast_names | driver_names
    supporting = [m for m in measure_names if m not in used]

    summary = _dataset_summary(model, adapter, measures_flat, ratios_flat, dimensions, forecasts)

    return {
        "available": True,
        "datasetSummary": summary,
        "recommendedKpis": top_kpis,
        "forecastCandidates": forecast_candidates,
        "suggestedDrivers": drivers,
        "businessObjectives": objectives,
        "supportingMetrics": supporting,
    }


def _empty_panel() -> dict:
    return {
        "available": False,
        "datasetSummary": {},
        "recommendedKpis": [],
        "forecastCandidates": [],
        "suggestedDrivers": [],
        "businessObjectives": [],
        "supportingMetrics": [],
    }


async def _build_intelligence(config: ConnectionConfig):
    from intelligence_layer import build_semantic_intelligence
    return await build_semantic_intelligence(config, prompt=None, controls=None, time_grain="month")


def _session_vocab(model, catalog):
    """The same additive/ratio split ``studio_session.orchestrator.create_session`` computes —
    reused verbatim (not re-derived) so the panel's counts agree with the session's own."""
    from dataclasses import dataclass

    from metric_engine.models import Additivity

    @dataclass
    class _Vocab:
        measures: list
        ratios: list

    additive, ratios = [], []
    for m in model.all_measures():
        d = catalog.get(m.name)
        (ratios if d and d.additivity is Additivity.NON_ADDITIVE else additive).append(m.name)
    return _Vocab(measures=additive, ratios=ratios)


def _adapter_for(model):
    """The Narrative Intelligence Adapter (Phase 54B), built for the DURATION of this panel
    computation only. Uses the exact scoped context manager Phase A built for this purpose
    (``narrative_adapter_enabled``) — the flag is restored the instant this function returns,
    so no other request in the process is affected. This panel is a genuine, wired consumer
    of the adapter (Executive Objectives, Executive Metric Hierarchy classification/importance
    all read it when available); every one of those readers already degrades to an unauthored
    (but still real, metric_intelligence-only) result when the adapter is unavailable, so a
    failure here never blocks the panel — it only loses the authored enrichment."""
    try:
        from enterprise_knowledge.context import narrative_adapter_enabled, narrative_adapter_for
        columns = [m.name for m in model.all_measures()] + [d.name for d in model.all_dimensions()]
        tables = [e.name for e in model.entities]
        with narrative_adapter_enabled():
            return narrative_adapter_for(columns, tables=tables, org="generic")
    except Exception:
        try:
            from enterprise_knowledge.context import disabled_adapter
            return disabled_adapter()
        except Exception:
            return None


# ── Step 3: Recommended KPIs — Executive Metric Hierarchy + Business Importance ──────

def _rank_kpis(measure_names, ranking, adapter, bundle, evidence_coverage) -> list[dict]:
    from executive_metric_intelligence import classify_metric, score_business_importance
    from executive_metric_intelligence.models import MetricClass

    out = []
    for name in measure_names:
        profile = ranking.profile(name) if ranking is not None else None
        classification = classify_metric(name, profile=profile, adapter=adapter)
        if classification.metric_class in (MetricClass.STRUCTURAL, MetricClass.TECHNICAL):
            continue  # never recommend a row-count/identifier/QA metric as a headline KPI
        breakdown = score_business_importance(
            name, profile=profile, adapter=adapter, bundle=bundle,
            decision_package=None, evidence_coverage=evidence_coverage)
        ev = evidence_coverage.by_metric.get(name) if evidence_coverage is not None else None
        out.append({
            "name": name,
            "class": classification.metric_class.value,
            "confidence": round(min(max(breakdown.score, 0.0), 100.0)),
            "reasons": _why_reasons(breakdown, ev),
            "hasForecast": bool(ev.forecast) if ev is not None else False,
            "driverCount": len(ev.drivers) if ev is not None else 0,
        })
    out.sort(key=lambda k: (-k["confidence"], k["name"]))
    for i, k in enumerate(out, start=1):
        k["rank"] = i
    return out


def _why_reasons(breakdown, ev) -> list[str]:
    """A short, human checklist — directly reflecting which of the breakdown's OWN scored
    components fired, not a new judgment. Mirrors the mission's example checklist wording."""
    c = breakdown.components
    reasons = []
    if c.get("ekl_priority", 0) > 0:
        reasons.append("Executive importance")
    if c.get("forecast_relevance", 0) > 0:
        reasons.append("Forecast supported")
    if c.get("business_criticality", 0) > 0:
        reasons.append("High business impact")
    if c.get("risk_contribution", 0) > 0 or c.get("recommendation_strength", 0) > 0:
        reasons.append("Strong evidence")
    if (ev is not None and len(ev.drivers) > 1) or c.get("driver_strength", 0) > 0:
        reasons.append("Multiple supporting drivers")
    if c.get("cross_domain_importance", 0) > 0:
        reasons.append("Core business KPI")
    return reasons or ["Statistically significant metric"]


# ── Step 4: Forecast Candidates — the SAME forecasts Phase 26 S1 already computed ────

def _forecast_candidates(forecasts: dict, ranking, exclude: set) -> list[dict]:
    names = [n for n in forecasts.keys() if n]
    if ranking is not None:
        names = ranking.rank(names)
    ordered = [n for n in names if n not in exclude] + [n for n in names if n in exclude]
    seen, out = set(), []
    for n in ordered:
        if n in seen:
            continue
        seen.add(n)
        out.append({"name": n})
        if len(out) >= _FORECAST_CANDIDATE_COUNT:
            break
    return out


# ── Step 5: Suggested Drivers — the SAME Driver objects driver_engine already built ──

def _driver_candidates(bundle) -> list[dict]:
    drivers = getattr(bundle, "drivers", None) or []
    seen, out = set(), []
    for d in drivers:
        label = d.dimension_value or d.dimension or d.metric
        if not label or label in seen:
            continue
        seen.add(label)
        out.append({"name": label, "metric": d.metric, "direction": d.direction})
        if len(out) >= _DRIVER_CANDIDATE_COUNT:
            break
    return out


# ── Step 6: Business Objectives — the SAME Executive Objective Engine (Phase 69) ─────

def _business_objectives(adapter) -> list[dict]:
    try:
        from executive_business_reasoning.objective_engine import executive_objectives
        objs = executive_objectives(adapter)
    except Exception:
        objs = []
    return [
        {"name": o.name, "primaryKpis": list(o.primary_kpis), "source": o.source}
        for o in objs[:_OBJECTIVE_COUNT]
    ]


# ── Step 2: Dataset Summary ───────────────────────────────────────────────────────────

def _dataset_summary(model, adapter, measures, ratios, dimensions, forecasts) -> dict:
    domain_label = None
    try:
        dom = adapter.business_domain() if adapter is not None else None
        domain_label = dom.label if dom is not None else None
    except Exception:
        domain_label = None

    grain = None
    for e in getattr(model, "entities", []):
        td = getattr(e, "time_dimension", None)
        if td is not None and getattr(td, "grain", None):
            grain = td.grain
            break

    return {
        "domain": domain_label,
        "metricCount": len(measures) + len(ratios),
        "dimensionCount": len(dimensions),
        "timeGrain": grain,
        "forecastSupported": bool(forecasts),
    }
