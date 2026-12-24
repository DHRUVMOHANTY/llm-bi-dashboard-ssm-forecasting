"""Phase 55A / 55B / 55C / 55D / 55E / 55F / 65A / 65B — Narrative, Decision, StoryPlan, Dashboard,
Memo, Risk, Recommendation and Executive Briefing Enrichment.

Deterministic, read-only enrichment of the canonical narrative's wording (55A/55B), decision
rationale (55C), StoryPlan metadata (55D), dashboard schema metadata (55E), executive memo
schema metadata (55F), risk/recommendation wording (65A), and the autonomous-mode executive
briefing (65B) using the authored business semantics exposed by the Phase 54B Narrative Adapter.
Additive and definitional only; disabled → byte-identical. See :mod:`narrative_enrichment.enrich`.
"""

from .enrich import (
    build_enrichment,
    enrich_briefing,
    enrich_dashboard_schema,
    enrich_decision_package,
    enrich_memo_schema,
    enrich_narrative_authority,
    enrich_recommendation,
    enrich_risk,
    enrich_story_plan,
    enrichment_metrics,
    resolves_to_authored_kpi,
    unsupported_statement_count,
)

__all__ = [
    "enrich_narrative_authority",
    "enrich_decision_package",
    "enrich_story_plan",
    "enrich_dashboard_schema",
    "enrich_memo_schema",
    "enrich_risk",
    "enrich_recommendation",
    "enrich_briefing",
    "build_enrichment",
    "enrichment_metrics",
    "resolves_to_authored_kpi",
    "unsupported_statement_count",
]
