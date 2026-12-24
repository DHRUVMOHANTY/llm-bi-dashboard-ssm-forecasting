"""
Business Context (Phase 54A) — additive Enterprise Intelligence Integration.

A reusable **Business Context Builder** that transforms already-resolved business concepts into one
canonical, immutable, deterministic :class:`BusinessContext` object for downstream consumers
(Narrative Authority, StoryPlan, Decision Intelligence, Dashboard, Presentation, Memo,
Explainability).

Phase 54A is **infrastructure only** — no consumer is wired, no runtime behaviour changes, no
output changes. This subpackage is entirely additive: it imports the existing EKL resolver read-only
and adds nothing to the live path.

    from enterprise_knowledge.context import build_business_context
    ctx = build_business_context(["revenue", "churn_rate"], tables=["crm"], org="generic")
    ctx.fingerprint()                       # stable, deterministic content hash
    NarrativeContextView(ctx).narrative_hint
"""

from __future__ import annotations

from .builder import build_business_context
from .interfaces import (
    CONSUMER_VIEWS, DashboardContextView, DecisionContextView, ExplainabilityContextView,
    MemoContextView, NarrativeContextView, PresentationContextView, StoryPlanContextView,
)
from .narrative_adapter import (
    BusinessDecisionContext, BusinessDomainContext, BusinessKPIContext, BusinessNarrativeHints,
    BusinessReasoningContext, BusinessRelationshipContext, BusinessRuleContext,
    ExplainabilityContext, NarrativeIntelligenceAdapter, adapter_enabled, disabled_adapter,
    narrative_adapter_enabled, narrative_adapter_for, narrative_adapter_from_context,
)
from .models import (
    BusinessConfidence, BusinessContext, BusinessContextCompleteness, BusinessDecision,
    BusinessDimension, BusinessDomain, BusinessEvent, BusinessKPI, BusinessLineage,
    BusinessMetric, BusinessNarrativeHint, BusinessReasoning, BusinessRelationship,
    BusinessRule, InheritanceEntry, ResolutionStep,
)

__all__ = [
    # builder
    "build_business_context",
    # canonical object + contracts
    "BusinessContext", "BusinessDomain", "BusinessMetric", "BusinessDimension", "BusinessKPI",
    "BusinessRelationship", "BusinessRule", "BusinessEvent", "BusinessDecision",
    "BusinessNarrativeHint", "BusinessReasoning", "BusinessLineage", "BusinessConfidence",
    "ResolutionStep", "InheritanceEntry", "BusinessContextCompleteness",
    # consumer interfaces (prepared, unwired)
    "NarrativeContextView", "StoryPlanContextView", "DecisionContextView", "DashboardContextView",
    "PresentationContextView", "MemoContextView", "ExplainabilityContextView", "CONSUMER_VIEWS",
    # narrative intelligence adapter (Phase 54B — prepared, unwired, disabled by default)
    "NarrativeIntelligenceAdapter", "narrative_adapter_for", "narrative_adapter_from_context",
    "disabled_adapter", "adapter_enabled", "narrative_adapter_enabled",
    "BusinessDomainContext", "BusinessKPIContext", "BusinessReasoningContext", "BusinessRuleContext",
    "BusinessRelationshipContext", "BusinessNarrativeHints", "BusinessDecisionContext",
    "ExplainabilityContext",
]
