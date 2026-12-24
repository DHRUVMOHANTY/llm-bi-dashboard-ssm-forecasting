"""
Phase 66A — Executive Intelligence QA Engine: dataset runner.

Executes the REAL, already-shipped reasoning pipeline (semantic model -> Narrative Adapter ->
RequestIntelligence -> root cause -> narrative authority -> DecisionPackage -> ExecutiveBriefing)
for a named dataset, and hands the resulting artifacts to :mod:`qa_engine.checks`. This module
computes nothing about business meaning itself — it only calls the existing engines and inspects
what they returned.

Two tiers:
  * "full"    — a real connector-backed dataset. Runs the complete pipeline end to end.
  * "columns" — no dataset file exists for this domain yet. Builds the Narrative Adapter from a
                representative column list (drawn from the pack's own authored KPI concepts) so
                domain resolution and enrichment wiring can still be checked, but driver/forecast
                checks that need real query results are marked not-applicable and the result is
                flagged so it is never confused with a "full" result in the scorecard.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import checks


@dataclass
class DomainResult:
    name: str
    tier: str
    resolved_domain: str | None = None
    resolved_confidence: float | None = None
    metric: str | None = None
    check_results: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)
    error: str | None = None
    sample_recommendation: str = ""
    sample_risk: str = ""
    sample_briefing: str = ""
    plausibility_confidence: float | None = None
    plausibility_reasons: list = field(default_factory=list)
    metric_class: str | None = None
    business_importance_score: float | None = None


async def run_full(name: str, cfg) -> DomainResult:
    """Run the complete pipeline against a real, connector-backed dataset."""
    from runtime_query_engine import default_engine
    from enterprise_knowledge.context import narrative_adapter_enabled, narrative_adapter_for
    from intelligence_layer import build_semantic_intelligence
    from studio_session.orchestrator import _headline_from_ranking
    from decision_intelligence import build_decision_package

    res = DomainResult(name=name, tier="full")
    try:
        # Phase A hardening — EKL_NARRATIVE_ADAPTER is scoped to this block and restored on exit
        # (exception-safe, nested-safe), instead of being permanently mutated for the rest of the
        # process. See enterprise_knowledge.context.narrative_adapter_enabled's docstring.
        with narrative_adapter_enabled():
            eng = default_engine.get_bundle(cfg)
            model = eng.model
            columns = [m.name for m in model.all_measures()] + [d.name for d in model.all_dimensions()]
            tables = [e.name for e in model.entities]
            adapter = narrative_adapter_for(columns, tables=tables, org="generic", force_enabled=True)
            dom = adapter.business_domain()
            res.resolved_domain = dom.domain if dom else None
            res.resolved_confidence = round(dom.confidence, 3) if dom else None

            intel = await build_semantic_intelligence(cfg, adapter=adapter)
            bundle = intel.bundle
            metric = _headline_from_ranking(intel.ranking, bundle, adapter=adapter) or "Revenue"
            res.metric = metric

            rc = None
            try:
                from entity_intelligence import analyze_root_cause
                rc = analyze_root_cause(cfg, metric)
            except Exception as e:
                res.notes.append(f"root cause skipped: {type(e).__name__}: {e}")

            narrative_authority = None
            try:
                from executive_narrative import build_narrative_authority
                narrative_authority = build_narrative_authority(
                    rc, legacy_hint=getattr(bundle, "archetype_id", None), adapter=adapter)
            except Exception as e:
                res.notes.append(f"narrative authority skipped: {type(e).__name__}: {e}")

            decision_pkg = None
            try:
                decision_pkg = build_decision_package(
                    metric=metric, authority=narrative_authority, rc=rc,
                    bundle=bundle, ranking=intel.ranking, adapter=adapter)
            except Exception as e:
                res.notes.append(f"decision package skipped: {type(e).__name__}: {e}")

            briefing = getattr(intel.plan, "briefing", None)

            res.check_results["driver_quality"] = checks.check_driver_quality(bundle)
            res.check_results["recommendation_quality"] = checks.check_recommendation_quality(bundle)
            res.check_results["risk_quality"] = checks.check_risk_quality(bundle)
            res.check_results["forecast_quality"] = checks.check_forecast_quality(bundle, decision_pkg, metric)
            res.check_results["narrative_completeness"] = checks.check_narrative_completeness(briefing, decision_pkg)
            res.check_results["consistency"] = checks.check_consistency(bundle, briefing, decision_pkg, metric)
            res.check_results["traceability"] = checks.check_traceability(bundle, decision_pkg, adapter)

            # Phase 66B — Business Plausibility (runs on the SANITIZED bundle: the live orchestrator
            # already calls business_plausibility.validate/sanitize inside _build_canonical_analysis;
            # this harness calls the same module directly here so the QA report reflects the identical
            # rule set, whether or not this particular dataset ever goes through the Studio session path).
            import business_plausibility as bp
            plausibility = bp.validate(bundle, briefing=briefing, decision_pkg=decision_pkg,
                                       adapter=adapter, metric=metric, domain=res.resolved_domain or "")
            res.check_results["metric_ranges"] = checks.check_metric_ranges(bundle, adapter)
            res.check_results["derived_kpis"] = checks.check_derived_kpis(bundle)
            res.check_results["business_semantics"] = checks.check_business_semantics(bundle, briefing, decision_pkg)
            res.check_results["forecast_plausibility"] = checks.check_forecast_plausibility(bundle, decision_pkg)
            res.check_results["narrative_duplication"] = checks.check_duplicate_narrative(bundle, briefing)
            res.check_results["domain_constraints"] = checks.check_domain_constraints(bundle, adapter)
            res.plausibility_confidence = plausibility.confidence_score
            res.plausibility_reasons = plausibility.confidence_reasons

            # Phase 67A — Executive Metric Intelligence (same non-fatal, reuse-the-rule discipline).
            res.check_results["headline_priority"] = checks.check_headline_priority(
                intel.ranking, metric, adapter, bundle)
            res.check_results["metric_class"] = checks.check_metric_class(intel.ranking, adapter)
            res.check_results["business_importance"] = checks.check_business_importance(
                metric, intel.ranking, adapter, bundle, decision_pkg)
            res.check_results["structural_metric_usage"] = checks.check_structural_metric_usage(
                bundle, intel.ranking, adapter)
            try:
                from executive_metric_intelligence import classify_metric, score_business_importance
                profile = intel.ranking.profile(metric) if intel.ranking else None
                res.metric_class = classify_metric(metric, profile, adapter).metric_class.value
                res.business_importance_score = score_business_importance(
                    metric, profile, adapter, bundle, decision_pkg).score
            except Exception as e:
                res.notes.append(f"metric classification skipped: {type(e).__name__}: {e}")

            # v1.2 Business Analytics Refinement checks (same non-fatal, reuse-the-rule discipline).
            res.check_results["recommendation_domain"] = checks.check_recommendation_domain(
                bundle, res.resolved_domain)
            measure_names = [m.name for m in model.all_measures()]
            res.check_results["prompt_dataset_alignment"] = checks.check_prompt_dataset_alignment(measure_names)
            try:
                from query_dashboard.forecast_enrich import forecasts_for
                forecasts = await forecasts_for(cfg)
                res.check_results["forecast_explanation"] = checks.check_forecast_explanation(forecasts)
            except Exception as e:
                res.notes.append(f"forecast explanation check skipped: {type(e).__name__}: {e}")
            res.check_results["business_language"] = checks.check_business_language(narrative_authority)
            res.check_results["structural_metric_visibility"] = checks.check_structural_metric_visibility(
                bundle, intel.ranking, adapter)
            res.check_results["executive_evidence_chain"] = checks.check_executive_evidence_chain(decision_pkg)

            # v2.0 Task 3/4 — Business Causality Validation (Ruleset 8).
            res.check_results["causal_validity"] = checks.check_causal_validity(
                bundle, briefing, decision_pkg, adapter)

            # Phase 69 — Executive Business Reasoning Engine (contradictions + insight quality).
            res.check_results["executive_reasoning"] = checks.check_executive_reasoning(
                bundle, adapter, metric, briefing=briefing, decision_pkg=decision_pkg)

            recs = list(getattr(bundle, "recommendations_v2", None) or [])
            risks = list(getattr(bundle, "risks", None) or [])
            if recs:
                res.sample_recommendation = recs[0].rationale
            if risks:
                res.sample_risk = risks[0].impact
            if briefing is not None:
                res.sample_briefing = getattr(briefing, "situation", "")
    except Exception as e:
        res.error = f"{type(e).__name__}: {e}"
    return res


def run_columns_only(name: str, columns: list[str], tables: list[str]) -> DomainResult:
    """No dataset file exists for this domain — validate EKL resolution + enrichment wiring
    against a representative column list, using synthetic (clearly-labeled) evidence objects so
    the risk/recommendation engines have something to reason over. Driver/forecast checks that
    require real query results are marked not-applicable; this result is tier="columns" so it is
    never scored alongside a "full" pipeline run."""
    from enterprise_knowledge.context import narrative_adapter_enabled, narrative_adapter_for
    from risk_engine import build_risks
    from recommendation_engine import build_recommendations

    res = DomainResult(name=name, tier="columns")
    try:
        # Phase A hardening — scoped, not a permanent process-wide mutation (see run_full above).
        with narrative_adapter_enabled():
            adapter = narrative_adapter_for(columns, tables=tables, org="generic", force_enabled=True)
            dom = adapter.business_domain()
            res.resolved_domain = dom.domain if dom else None
            res.resolved_confidence = round(dom.confidence, 3) if dom else None
            if dom is None or not adapter.is_available:
                res.notes.append("domain did not resolve confidently against any authored pack")
                return res

            metric = columns[0]
            res.metric = metric

            class _Fig:
                forecast_growth = 12.0
                forecast_horizon = 12
                delta_pct = 15.0
                period = "YoY"

            class _Driver:
                def __init__(self, metric):
                    self.metric = metric
                    self.driver_type = "concentration"
                    self.direction = "positive"
                    self.contribution_pct = 65.0
                    self.dimension = tables[0] if tables else "Segment"
                    self.dimension_value = "TopSegment"
                    self.confidence = 0.7
                    self.period = "YoY"
                    self.explanation = f"TopSegment contributed 65% of {metric} growth."

            figures = {metric: _Fig()}
            risks = build_risks(figures=figures, drivers=[_Driver(metric)], forecasts={},
                                lead_metric=metric, adapter=adapter)
            recs = build_recommendations(figures=figures, drivers=[_Driver(metric)], risks=[],
                                         forecasts={}, lead_metric=metric, adapter=adapter)

            class _Bundle:
                pass
            b = _Bundle()
            b.drivers = [_Driver(metric)]
            b.risks = risks
            b.recommendations_v2 = recs
            b.figures = figures

            res.check_results["recommendation_quality"] = checks.check_recommendation_quality(b)
            res.check_results["risk_quality"] = checks.check_risk_quality(b)
            res.check_results["traceability"] = checks.check_traceability(b, None, adapter)
            res.notes.append("synthetic evidence used (no production sample dataset authored yet) — "
                             "driver_quality/forecast_quality/consistency/narrative_completeness "
                             "are not applicable at this tier")
            if recs:
                res.sample_recommendation = recs[0].rationale
            if risks:
                res.sample_risk = risks[0].impact
    except Exception as e:
        res.error = f"{type(e).__name__}: {e}"
    return res
