"""
Phase 59A — Canonical Executive Analysis.

The single source of truth built once per studio request. All surface renderers
(dashboard, presentation, memo) consume this object read-only. No renderer
independently performs business reasoning.

Every GENERATE, REFOCUS, CHANGE_SURFACE, or PACKAGE action computes exactly ONE
CanonicalExecutiveAnalysis and threads it to every surface produced by that action.
The orchestrator stamps the pre-computed objects onto schemas via _inject_from_canonical;
it never re-derives them per surface.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class CanonicalExecutiveAnalysis:
    """Immutable intelligence payload for one studio request.

    Built exactly once per GENERATE / PACKAGE action and shared across all
    surfaces produced by that action. Every renderer consumes its intelligence
    fields read-only; the injection helpers stamp pre-computed objects onto
    surface schemas rather than re-deriving them.

    Any field may be None when the corresponding engine was unavailable or
    raised an exception. Consumers must guard on None before use.
    """

    # ── Phase 28: Intelligence Layer (bundle + plan + forecasts + findings + ranking) ──
    bundle: Any = None           # enterprise_narrative.AnalyticsBundle
    plan: Any = None             # analysis_planner.AnalysisPlan
    forecasts: dict = field(default_factory=dict)  # {metric_name: ForecastResult}
    findings: Any = None         # semantic_cognition_adapter.FindingBundle (fb)
    ranking: Any = None          # metric_intelligence.MetricRanking
    # Evidence Coverage Sprint — additive, wider-candidate-set forecast/driver/risk/recommendation
    # evidence (evidence_coverage.EvidenceCoverage). NOT read by headline ranking or by any
    # renderer; carried here only so a future sprint can consume it without re-deriving.
    evidence_coverage: Any = None

    # ── Headline metric ────────────────────────────────────────────────────────────────
    metric: str = "Revenue"

    # ── Phase 66B: Business Plausibility ────────────────────────────────────────────────
    # Computed right after the bundle/ranking/metric above, before root-cause/decision-chain
    # reasoning consumes them — so a sanitized (impossible-value-suppressed) figure registry is
    # what every downstream engine sees. None when the validator itself raised (never fatal) or
    # hasn't run yet (e.g. a session predating this phase).
    plausibility: Any = None     # business_plausibility.PlausibilityReport

    # ── Phase 69: Executive Business Reasoning Engine ───────────────────────────────────
    # Computed right after Business Plausibility, before root-cause/decision-chain reasoning —
    # reasons about business OBJECTIVES and KPI RELATIONSHIPS rather than the single headline
    # metric in isolation. Contradictions (Module 9) are re-checked once decision_package exists
    # (see reasoner.refresh_contradictions) — every other field is set once and never mutated.
    reasoning: Any = None        # executive_business_reasoning.ReasoningBundle

    # ── Phase 35: Entity / root-cause intelligence ─────────────────────────────────────
    root_cause: Any = None       # entity_intelligence.RootCauseResult

    # ── Phase 36: Narrative authority ─────────────────────────────────────────────────
    narrative_authority: Any = None  # executive_narrative.NarrativeAuthority

    # ── Phase 37–39: Decision chain ───────────────────────────────────────────────────
    decision_package: Any = None     # decision_intelligence.DecisionPackage
    evidence_graph: Any = None       # evidence_graph.EvidenceGraph
    outcome_model: Any = None        # outcome_modeling.OutcomeModel (build_scenarios result)
    execution_plan: Any = None       # execution_intelligence.ExecutionPlan

    # ── Phase 45/46: Story (set after first surface schema is built) ───────────────────
    # These are written once during the first _inject_from_canonical call and then
    # reused for every subsequent surface in the same action. They remain None until a
    # surface schema exists, because compose_from_decision_layer reads the decisionLayer
    # block that the builder stamps onto the schema.
    story_thesis: dict | None = None   # canonical thesis dict; also copied to session.story_thesis
    story_plan: Any = None             # presentation_planner.StoryPlan
