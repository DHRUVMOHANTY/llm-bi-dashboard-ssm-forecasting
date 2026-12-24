"""
Phase 71, Step 2 — Failure Attribution.

For every failure code Phase 70 can emit, a static, architecturally-grounded (root_cause, module,
rule, repair) tuple — grounded because this whole session built, audited, or fixed every module
named here (v2.0's ``ANALYTICS_ENGINE_AUDIT.md`` traced the KPI-ranking pipeline end to end; Phase
69 built ``executive_business_reasoning``; Phase 70 built the evaluators that FOUND these failures
in the first place). This is deterministic domain knowledge, not a guess and not an LLM: the same
architectural fact is returned for the same code every time.

Per-dashboard instance detail (Step 3's "true root cause" — e.g. actual authored importance
numbers) is added by :mod:`headline_trace`/:mod:`objective_trace` where it can be resolved live;
this module supplies the static half every attribution always carries.
"""
from __future__ import annotations

from analytics_evaluation.models import Finding, ParsedDashboard

from .models import Attribution

# code -> (root_cause, module, rule, repair)
ATTRIBUTION_TABLE: dict[str, tuple[str, str, str, str]] = {
    "F001": (
        "Headline metric ranking favored magnitude/tier over business objective alignment.",
        "executive_metric_intelligence.headline / metric_intelligence.build_metric_ranking",
        "ROLE_TIER_SCORE (currency-additive tier-1) outranks a ratio/rate tier-2 KPI when the "
        "metric is unauthored in the resolved Knowledge Pack.",
        "Increase Executive Objective weight relative to the raw magnitude/tier score in the "
        "headline gate; author the metric as a KPI in the resolved Knowledge Pack.",
    ),
    "F002": (
        "A currency-format KPI was selected as headline despite ratio/rate KPI alternatives "
        "being available on the same dashboard.",
        "executive_metric_intelligence.classifier / dashboard_intelligence.widget_planner",
        "classify_metric()'s unauthored-fallback branch promotes tier-1 currency metrics to "
        "EXECUTIVE by default.",
        "Author the metric as a KPI in the resolved Knowledge Pack so classify_metric resolves "
        "it via the authored branch, not the tier-based fallback.",
    ),
    "F003": (
        "A recommendation was emitted with no rationale and no supporting drivers/risks/forecasts.",
        "recommendation_engine.build_recommendations",
        "Minimum supporting-evidence count is ~1 signal, not the mission's own '>=3 independent "
        "signals' bar.",
        "Raise the minimum supporting-evidence count required before a recommendation is emitted.",
    ),
    "F004": (
        "Two narrative blocks (headline/summary/driver/risk/recommendation) restate the same "
        "evidence in different wording.",
        "narrative_planner / executive_narrative / narrative_graph.render_dashboard",
        "No cross-surface semantic-deduplication pass runs between drivers/risks/recommendations "
        "before rendering.",
        "Add a token-similarity dedup pass across rendered narrative blocks, matching "
        "executive_business_reasoning.insight_quality's novelty check.",
    ),
    "F005": (
        "A forecast is rendered with no confidence figure and/or no best/worst-case scenario band.",
        "connector_forecasting.engine / dashboard_intelligence.forecast_confidence",
        "forecast_why() computes explanation from statistical signals only (history length, "
        "quality label, growth %) — never a named business driver.",
        "Wire forecast_why() to bundle.drivers so the forecast explanation names an actual "
        "resolved business driver, not just a statistical proxy.",
    ),
    "F006": (
        "A domain's expected executive concept (e.g. HR's Retention/Attrition/Hiring/Engagement) "
        "is not discussed anywhere on the dashboard.",
        "enterprise_knowledge / executive_business_reasoning.objective_engine",
        "The narrative/summary builder does not consult authored or derived Executive Objectives "
        "when selecting what to discuss.",
        "Wire executive_business_reasoning.objective_engine's objective match into the narrative "
        "and executive-summary builders.",
    ),
    "F007": (
        "A driver is rendered with no supporting evidence text and/or confidence below a "
        "reasonable floor.",
        "driver_engine.engine",
        "No minimum confidence/evidence floor is enforced before a Driver is rendered.",
        "Suppress or downweight drivers below a minimum confidence/evidence threshold before "
        "rendering.",
    ),
    "F008": (
        "The displayed confidence score/label is not consistent with its own supporting factors.",
        "decision_intelligence.confidence",
        "The confidence LABEL (Low/Good/High) is derived independently of the weighted score, so "
        "the two can drift apart.",
        "Derive the confidence label directly from the weighted score band, never independently.",
    ),
    "F009": (
        "The executive summary text does not match what the dashboard's own KPIs/findings show.",
        "schema_assembler / executive_narrative",
        "The executive summary is assembled from a different finding set than the one driving the "
        "rendered KPI tiles.",
        "Assemble the executive summary from the SAME finding set that drives the rendered KPIs.",
    ),
    "F010": (
        "A risk names a metric with no authored or causal-graph relationship to the headline/"
        "driver set.",
        "risk_engine.build_risks",
        "Risk-to-metric linkage is not validated against the headline's causal-graph neighbors "
        "before the risk is emitted.",
        "Require a risk's metric to match an authored causal-graph neighbor of the headline metric.",
    ),
    "F011": (
        "A recommendation has no concrete action clause.",
        "recommendation_engine.build_recommendations",
        "The action field is not required to be non-empty before a Recommendation is emitted.",
        "Require a non-empty, imperative action clause before a recommendation is emitted.",
    ),
    "F012": (
        "The same metric dominates the headline, drivers, risks, and recommendations together.",
        "query_dashboard.builder._lead_with / dashboard_intelligence.widget_planner",
        "Section-level metric selection reuses the lead/focus metric everywhere instead of "
        "diversifying by section intent.",
        "Diversify section-level metric selection instead of reusing the lead metric in every "
        "section.",
    ),
    "F013": (
        "A percentage is displayed with no attached label explaining what it measures.",
        "fact_registry.labeling / trust_layer.metric_context_registry",
        "A canonical labeling module (context_label()) exists but is not called at most "
        "percentage-rendering call sites (v2.0 audit finding, still true).",
        "Wire context_label() into every percentage-rendering call site.",
    ),
    "F014": (
        "A driver's contribution percentage exceeds +/-100%, a logically impossible value.",
        "driver_engine.engine",
        "contribution_pct is not clamped or validated against a [-100, 100] bound at construction "
        "time.",
        "Validate and clamp contribution_pct at Driver-construction time.",
    ),
    "F015": (
        "A KPI's rendered value falls outside its authored plausible range.",
        "business_plausibility.constraints",
        "check_metric_ranges()/sanitize_invalid_figures() is not applied on this render path.",
        "Ensure every render path calls business_plausibility.validate()/sanitize() before display.",
    ),
    "F016": (
        "The dashboard's content does not match its classified/resolved domain.",
        "enterprise_knowledge.resolver",
        "Domain resolution confidence threshold is permissive enough to accept a weak match.",
        "Raise the domain-resolution confidence floor before applying domain-specific concepts.",
    ),
    "F017": (
        "The same generic headline/narrative text is reused verbatim across unrelated domains.",
        "narrative_planner.select_archetype / executive_narrative",
        "A generic archetype template is selected without checking whether the Narrative Adapter "
        "(authored domain knowledge) was actually available.",
        "Gate generic archetype narration behind an explicit adapter-availability check; prefer "
        "the authored narrative hint when available.",
    ),
    "F018": (
        "A metric was selected because of its absolute magnitude/currency format, not its "
        "business-ratio relevance.",
        "metric_intelligence.build_metric_ranking",
        "ROLE_TIER_SCORE privileges CURRENCY_ADDITIVE (tier-1) over RATIO (tier-2) by "
        "construction — additivity metadata, not business signal (v2.0's own root-cause finding).",
        "This is the SAME root cause as F001 — the systemic one. See "
        "EXECUTIVE_KPI_SELECTION_AUDIT.md (v2.0) for the full fix already applied to the live "
        "reasoning path; this failure persists in dashboards generated/rendered before that fix "
        "or via a render path the fix doesn't cover.",
    ),
    "F019": (
        "The exact same sentence is repeated verbatim in two places on the same dashboard.",
        "narrative_graph.render_dashboard / render_memo",
        "No exact-text dedup pass runs across rendered narrative blocks before display.",
        "Add an exact-text dedup pass across every rendered narrative block.",
    ),
    "F020": (
        "The headline is a generic, metric-less templated phrase (e.g. 'X Has Plateaued').",
        "narrative_planner.select_archetype / executive_narrator",
        "The archetype template names a generic trend word, never the actual headline KPI's "
        "business concept.",
        "Require the archetype template to interpolate the actual headline KPI's business concept "
        "name, not just a generic trend word.",
    ),
}


def attribute_finding(dash: ParsedDashboard, finding: Finding) -> Attribution:
    """The static attribution for one Finding — always returns something (a code not yet in the
    table degrades to an honest 'unmapped' attribution, never a fabricated guess)."""
    entry = ATTRIBUTION_TABLE.get(finding.code)
    if entry is None:
        return Attribution(code=finding.code, dashboard_id=dash.dashboard_id,
                            root_cause="No attribution authored yet for this failure code.",
                            module="unknown", rule="unknown",
                            repair="Author an attribution table entry for this code.",
                            detail=finding.message)
    root_cause, module, rule, repair = entry
    return Attribution(code=finding.code, dashboard_id=dash.dashboard_id, root_cause=root_cause,
                        module=module, rule=rule, repair=repair, detail=finding.message)


def attribute_dashboard(dash: ParsedDashboard, findings: list[Finding]) -> list[Attribution]:
    return [attribute_finding(dash, f) for f in findings]
