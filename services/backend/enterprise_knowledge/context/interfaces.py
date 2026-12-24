"""
Business Context — consumer interfaces (Phase 54A).

Read-only *views* onto the immutable :class:`BusinessContext`, one per future consumer. They are
**prepared but not wired**: this phase changes no consumer, no narrative, no dashboard, no memo, no
recommendation. Each view is a thin, side-effect-free lens that exposes exactly the slice a consumer
will eventually read, so that when a consumer is migrated (a later phase) it reads from the one
canonical object rather than re-deriving business metadata.

Every view holds the same frozen context by reference (no copying, no duplicated metadata) and only
*returns* slices — it never mutates the context or the runtime.
"""

from __future__ import annotations

from dataclasses import dataclass

from .models import (
    BusinessContext, BusinessDecision, BusinessDimension, BusinessEvent, BusinessKPI,
    BusinessMetric, BusinessNarrativeHint, BusinessReasoning, BusinessRelationship,
    BusinessRule, InheritanceEntry, ResolutionStep,
)


@dataclass(frozen=True)
class _View:
    """Base: a read-only lens over one canonical context."""
    context: BusinessContext

    @property
    def domain(self):
        return self.context.domain

    @property
    def is_confident(self) -> bool:
        return self.context.is_confident


@dataclass(frozen=True)
class NarrativeContextView(_View):
    """For Narrative Authority: the narrative scaffolding, reasoning and executive decisions —
    everything needed to phrase (never to fabricate) a business narrative."""

    @property
    def narrative_hint(self) -> BusinessNarrativeHint | None:
        return self.context.narrative_hint

    @property
    def reasoning(self) -> tuple[BusinessReasoning, ...]:
        return self.context.reasoning

    @property
    def decisions(self) -> tuple[BusinessDecision, ...]:
        return self.context.decisions

    def reasoning_for_kpi(self, kpi_id: str) -> BusinessReasoning | None:
        return self.context.reasoning_for_kpi(kpi_id)


@dataclass(frozen=True)
class StoryPlanContextView(_View):
    """For StoryPlan: the KPIs, their relationships and the events that reshape the story —
    the material for ordering beats. (Ordering itself stays in StoryPlan; this only supplies.)"""

    @property
    def kpis(self) -> tuple[BusinessKPI, ...]:
        return self.context.kpis

    @property
    def resolved_kpis(self) -> tuple[BusinessKPI, ...]:
        return tuple(k for k in self.context.kpis if k.resolved_in_schema)

    @property
    def relationships(self) -> tuple[BusinessRelationship, ...]:
        return self.context.relationships

    @property
    def events(self) -> tuple[BusinessEvent, ...]:
        return self.context.events


@dataclass(frozen=True)
class DecisionContextView(_View):
    """For Decision Intelligence: authored executive decisions with their triggers, plus the
    reasoning and confidence that justify each."""

    @property
    def decisions(self) -> tuple[BusinessDecision, ...]:
        return self.context.decisions

    @property
    def reasoning(self) -> tuple[BusinessReasoning, ...]:
        return self.context.reasoning

    @property
    def events(self) -> tuple[BusinessEvent, ...]:
        return self.context.events

    def decisions_for_kpi(self, kpi_id: str) -> tuple[BusinessDecision, ...]:
        return tuple(d for d in self.context.decisions if d.source_kpi == kpi_id)


@dataclass(frozen=True)
class DashboardContextView(_View):
    """For Dashboard generation: the resolved metrics, dimensions and KPIs to lay out. (Layout stays
    in the dashboard engine; this only supplies the resolved, unit-aware material.)"""

    @property
    def metrics(self) -> tuple[BusinessMetric, ...]:
        return self.context.metrics

    @property
    def dimensions(self) -> tuple[BusinessDimension, ...]:
        return self.context.dimensions

    @property
    def kpis(self) -> tuple[BusinessKPI, ...]:
        return self.context.kpis

    @property
    def rules(self) -> tuple[BusinessRule, ...]:
        return self.context.rules


@dataclass(frozen=True)
class PresentationContextView(_View):
    """For Presentation generation: metrics + narrative hint + decisions — the deck's raw material."""

    @property
    def metrics(self) -> tuple[BusinessMetric, ...]:
        return self.context.metrics

    @property
    def narrative_hint(self) -> BusinessNarrativeHint | None:
        return self.context.narrative_hint

    @property
    def decisions(self) -> tuple[BusinessDecision, ...]:
        return self.context.decisions

    @property
    def reasoning(self) -> tuple[BusinessReasoning, ...]:
        return self.context.reasoning


@dataclass(frozen=True)
class MemoContextView(_View):
    """For Memo generation: reasoning, decisions and narrative — the prose material."""

    @property
    def reasoning(self) -> tuple[BusinessReasoning, ...]:
        return self.context.reasoning

    @property
    def decisions(self) -> tuple[BusinessDecision, ...]:
        return self.context.decisions

    @property
    def narrative_hint(self) -> BusinessNarrativeHint | None:
        return self.context.narrative_hint

    @property
    def rules(self) -> tuple[BusinessRule, ...]:
        return self.context.rules


@dataclass(frozen=True)
class ExplainabilityContextView(_View):
    """For Explainability: the full audit surface — per-column resolution trace, inheritance trace,
    and the lineage carried by every business object. Every recommendation should eventually be
    explainable from exactly this."""

    @property
    def resolution_trace(self) -> tuple[ResolutionStep, ...]:
        return self.context.resolution_trace

    @property
    def inheritance_trace(self) -> tuple[InheritanceEntry, ...]:
        return self.context.inheritance_trace

    @property
    def unresolved_columns(self) -> tuple[str, ...]:
        return self.context.unresolved_columns

    def lineage_index(self) -> dict[str, dict]:
        """A flat {objectRef → lineage dict} audit index over every traced object."""
        idx: dict[str, dict] = {}
        for m in self.context.metrics:
            if m.lineage:
                idx[f"metric:{m.column}"] = m.lineage.to_dict()
        for d in self.context.dimensions:
            if d.lineage:
                idx[f"dimension:{d.column}"] = d.lineage.to_dict()
        for k in self.context.kpis:
            if k.lineage:
                idx[f"kpi:{k.id}"] = k.lineage.to_dict()
        for r in self.context.rules:
            if r.lineage:
                idx[f"rule:{r.id}"] = r.lineage.to_dict()
        for e in self.context.events:
            if e.lineage:
                idx[f"event:{e.id}"] = e.lineage.to_dict()
        return idx


# The prepared-but-unwired consumer surface. A later phase migrates each consumer to read here.
CONSUMER_VIEWS = {
    "narrative_authority": NarrativeContextView,
    "story_plan": StoryPlanContextView,
    "decision_intelligence": DecisionContextView,
    "dashboard": DashboardContextView,
    "presentation": PresentationContextView,
    "memo": MemoContextView,
    "explainability": ExplainabilityContextView,
}
