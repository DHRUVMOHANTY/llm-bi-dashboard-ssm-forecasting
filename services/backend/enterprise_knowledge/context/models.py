"""
Business Context — object model (Phase 54A).

The **Business Context Object**: one canonical, deterministic, *immutable* projection of what the
Enterprise Knowledge Layer already knows about a resolved schema — the resolved domain, the
resolved concepts/KPIs/dimensions, the authored business rules, executive reasoning, relationships,
narrative templates, business events, executive decisions, and the full resolution + inheritance
trace.

Design contract (do not weaken):
  * **Immutable** — every class is a frozen dataclass; every collection is a ``tuple``. Nothing
    downstream can mutate a context.
  * **Deterministic** — no clocks, no randomness, no set iteration in output. Ordering is either the
    caller's column order or the pack's authored file order. ``fingerprint()`` is a stable content
    hash used to *prove* determinism.
  * **No heuristics, no LLM, no AI** — every field is either a resolution fact (from the mapper) or
    an authored-knowledge fact (lifted verbatim from the pack). Nothing is generated or scored here.
  * **Traceable** — every business object carries a :class:`BusinessLineage` back to its knowledge
    pack, concept, KPI, relationship, rule, reasoning, decision and confidence.
  * **No duplicated metadata** — reasoning objects are referenced (shared) by the metrics/KPIs they
    explain, never copied.

This module is pure contracts; :mod:`enterprise_knowledge.context.builder` assembles them.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field


# ── traceability spine ───────────────────────────────────────────────────────
@dataclass(frozen=True)
class BusinessLineage:
    """Where a business object came from — the audit trail for explainability.

    Every downstream recommendation should eventually be explainable purely from the lineage
    carried here (knowledge pack, concept, KPI, relationship, rule, reasoning, decision, confidence).
    """
    knowledge_pack: str                      # "generic/crm"
    source_module: str = ""                  # "own" | "core/finance" | "" (authored section)
    concept_id: str | None = None
    kpi_id: str | None = None
    relationship_ids: tuple[str, ...] = ()   # "from->to"
    rule_ids: tuple[str, ...] = ()
    event_id: str | None = None
    decision_source: str | None = None       # "kpi:<id>" | "event:<id>"
    resolution_method: str | None = None     # alias | token | embedding | None (authored)
    matched: str | None = None               # the alias/token/similarity that matched
    reasoning_ref: str | None = None         # KPI id whose reasoning explains this object
    confidence: float | None = None

    def to_dict(self) -> dict:
        return {
            "knowledgePack": self.knowledge_pack,
            "sourceModule": self.source_module,
            "conceptId": self.concept_id,
            "kpiId": self.kpi_id,
            "relationshipIds": list(self.relationship_ids),
            "ruleIds": list(self.rule_ids),
            "eventId": self.event_id,
            "decisionSource": self.decision_source,
            "resolutionMethod": self.resolution_method,
            "matched": self.matched,
            "reasoningRef": self.reasoning_ref,
            "confidence": (round(self.confidence, 4) if self.confidence is not None else None),
        }


@dataclass(frozen=True)
class BusinessConfidence:
    """A confidence value with its basis — never a bare float, always explainable."""
    value: float
    method: str = ""        # "domain_resolution" | alias | token | embedding | "authored"
    source: str = ""        # pack key / evidence signal

    def to_dict(self) -> dict:
        return {"value": round(self.value, 4), "method": self.method, "source": self.source}


# ── executive reasoning (lifted verbatim from a KPI) ─────────────────────────
@dataclass(frozen=True)
class BusinessReasoning:
    """The authored executive-reasoning block for a KPI — lifted, never generated."""
    kpi_id: str
    concept_id: str | None
    business_meaning: str = ""
    operational_meaning: str = ""
    typical_causes: str = ""
    business_impact: str = ""
    executive_decision: str = ""
    leading_indicators: tuple[str, ...] = ()
    lagging_indicators: tuple[str, ...] = ()
    related_kpis: tuple[str, ...] = ()
    narrative_trigger: str = ""
    lineage: BusinessLineage | None = None

    def to_dict(self) -> dict:
        return {
            "kpiId": self.kpi_id, "conceptId": self.concept_id,
            "businessMeaning": self.business_meaning,
            "operationalMeaning": self.operational_meaning,
            "typicalCauses": self.typical_causes,
            "businessImpact": self.business_impact,
            "executiveDecision": self.executive_decision,
            "leadingIndicators": list(self.leading_indicators),
            "laggingIndicators": list(self.lagging_indicators),
            "relatedKpis": list(self.related_kpis),
            "narrativeTrigger": self.narrative_trigger,
            "lineage": self.lineage.to_dict() if self.lineage else None,
        }


@dataclass(frozen=True)
class BusinessKPI:
    """An authored KPI, with its data-quality contract and reasoning; flagged whether its concept
    actually resolved in the current schema."""
    id: str
    name: str
    concept_id: str | None
    direction: str = ""
    format: str = ""
    resolved_in_schema: bool = False
    expected_units: str = ""
    expected_range: str = ""
    impossible_values: str = ""
    missing_value_rule: str = ""
    anomaly_rule: str = ""
    related_dimensions: tuple[str, ...] = ()
    reasoning: BusinessReasoning | None = None
    lineage: BusinessLineage | None = None

    def to_dict(self) -> dict:
        return {
            "id": self.id, "name": self.name, "conceptId": self.concept_id,
            "direction": self.direction, "format": self.format,
            "resolvedInSchema": self.resolved_in_schema,
            "expectedUnits": self.expected_units, "expectedRange": self.expected_range,
            "impossibleValues": self.impossible_values,
            "missingValueRule": self.missing_value_rule, "anomalyRule": self.anomaly_rule,
            "relatedDimensions": list(self.related_dimensions),
            "reasoning": self.reasoning.to_dict() if self.reasoning else None,
            "lineage": self.lineage.to_dict() if self.lineage else None,
        }


# ── resolved schema objects ──────────────────────────────────────────────────
@dataclass(frozen=True)
class BusinessMetric:
    """A resolved measure column — a business metric with units, polarity and reasoning."""
    column: str
    concept_id: str
    name: str
    concept_role: str
    entity_type: str
    unit: str
    aggregation: str
    polarity: str
    importance: float
    confidence: BusinessConfidence
    kpi_id: str | None = None
    reasoning: BusinessReasoning | None = None
    lineage: BusinessLineage | None = None

    def to_dict(self) -> dict:
        return {
            "column": self.column, "conceptId": self.concept_id, "name": self.name,
            "conceptRole": self.concept_role, "entityType": self.entity_type,
            "unit": self.unit, "aggregation": self.aggregation, "polarity": self.polarity,
            "importance": round(self.importance, 2),
            "confidence": self.confidence.to_dict(),
            "kpiId": self.kpi_id,
            "reasoning": self.reasoning.to_dict() if self.reasoning else None,
            "lineage": self.lineage.to_dict() if self.lineage else None,
        }


@dataclass(frozen=True)
class BusinessDimension:
    """A resolved dimension (or time) column — a business slicing axis with its hierarchy."""
    column: str
    concept_id: str
    name: str
    concept_role: str
    entity_type: str
    hierarchy: tuple[str, ...]
    confidence: BusinessConfidence
    lineage: BusinessLineage | None = None

    def to_dict(self) -> dict:
        return {
            "column": self.column, "conceptId": self.concept_id, "name": self.name,
            "conceptRole": self.concept_role, "entityType": self.entity_type,
            "hierarchy": list(self.hierarchy),
            "confidence": self.confidence.to_dict(),
            "lineage": self.lineage.to_dict() if self.lineage else None,
        }


@dataclass(frozen=True)
class BusinessRelationship:
    """An authored concept-to-concept relationship, flagged by whether each endpoint resolved."""
    from_concept: str
    to_concept: str
    type: str
    description: str = ""
    from_resolved: bool = False
    to_resolved: bool = False
    lineage: BusinessLineage | None = None

    def to_dict(self) -> dict:
        return {
            "from": self.from_concept, "to": self.to_concept, "type": self.type,
            "description": self.description,
            "fromResolved": self.from_resolved, "toResolved": self.to_resolved,
            "lineage": self.lineage.to_dict() if self.lineage else None,
        }


@dataclass(frozen=True)
class BusinessRule:
    """An authored business/data-quality rule."""
    id: str
    concept_id: str | None
    severity: str
    message: str
    lineage: BusinessLineage | None = None

    def to_dict(self) -> dict:
        return {
            "id": self.id, "conceptId": self.concept_id, "severity": self.severity,
            "message": self.message,
            "lineage": self.lineage.to_dict() if self.lineage else None,
        }


@dataclass(frozen=True)
class BusinessEvent:
    """An authored business event — a trigger, the KPIs it moves, and recommended decisions."""
    id: str
    trigger: str
    severity: str
    affected_kpis: tuple[str, ...]
    expected_narrative: str = ""
    recommended_decisions: tuple[str, ...] = ()
    lineage: BusinessLineage | None = None

    def to_dict(self) -> dict:
        return {
            "id": self.id, "trigger": self.trigger, "severity": self.severity,
            "affectedKpis": list(self.affected_kpis),
            "expectedNarrative": self.expected_narrative,
            "recommendedDecisions": list(self.recommended_decisions),
            "lineage": self.lineage.to_dict() if self.lineage else None,
        }


@dataclass(frozen=True)
class BusinessDecision:
    """An executive decision, lifted verbatim from an authored KPI decision or event recommendation.
    Nothing is generated — the builder only surfaces authored decisions with their trigger."""
    decision: str
    trigger: str = ""
    source_kpi: str | None = None
    source_event: str | None = None
    confidence: float | None = None
    lineage: BusinessLineage | None = None

    def to_dict(self) -> dict:
        return {
            "decision": self.decision, "trigger": self.trigger,
            "sourceKpi": self.source_kpi, "sourceEvent": self.source_event,
            "confidence": (round(self.confidence, 4) if self.confidence is not None else None),
            "lineage": self.lineage.to_dict() if self.lineage else None,
        }


@dataclass(frozen=True)
class BusinessNarrativeHint:
    """The authored narrative scaffolding (subjects, motifs, templates) — a hint for downstream
    narrative producers. Passed through verbatim; never rendered or filled here."""
    subject_singular: str = ""
    subject_plural: str = ""
    metric_noun: str = ""
    actor_terms: tuple[str, ...] = ()
    motifs: tuple[str, ...] = ()
    templates: tuple[tuple[str, str], ...] = ()   # (key, template) pairs, authored order
    lineage: BusinessLineage | None = None

    def to_dict(self) -> dict:
        return {
            "subjectSingular": self.subject_singular, "subjectPlural": self.subject_plural,
            "metricNoun": self.metric_noun, "actorTerms": list(self.actor_terms),
            "motifs": list(self.motifs),
            "templates": {k: v for k, v in self.templates},
            "lineage": self.lineage.to_dict() if self.lineage else None,
        }


# ── domain + traces ──────────────────────────────────────────────────────────
@dataclass(frozen=True)
class BusinessDomain:
    """The resolved domain and its provenance."""
    org: str
    business_unit: str
    domain: str
    label: str
    confidence: BusinessConfidence
    signals: tuple[str, ...] = ()
    inherits: tuple[str, ...] = ()
    knowledge_source: str = ""          # "generic/crm@1.0.0"
    validation_status: str = ""         # pack status (approved) — gate-served
    embedding_active: bool = False

    def to_dict(self) -> dict:
        return {
            "org": self.org, "businessUnit": self.business_unit, "domain": self.domain,
            "label": self.label, "confidence": self.confidence.to_dict(),
            "signals": list(self.signals), "inherits": list(self.inherits),
            "knowledgeSource": self.knowledge_source,
            "validationStatus": self.validation_status,
            "embeddingActive": self.embedding_active,
        }


@dataclass(frozen=True)
class ResolutionStep:
    """One column's resolution outcome — the per-column resolution trace."""
    column: str
    resolved: bool
    concept_id: str | None
    concept_role: str | None
    method: str
    matched: str
    confidence: float
    reason: str

    def to_dict(self) -> dict:
        return {
            "column": self.column, "resolved": self.resolved, "conceptId": self.concept_id,
            "conceptRole": self.concept_role, "method": self.method, "matched": self.matched,
            "confidence": round(self.confidence, 4), "reason": self.reason,
        }


@dataclass(frozen=True)
class InheritanceEntry:
    """Which concept ids the effective set drew from a given module — the inheritance trace."""
    module: str                         # "own" | "core/finance" | …
    concept_ids: tuple[str, ...]

    def to_dict(self) -> dict:
        return {"module": self.module, "conceptIds": list(self.concept_ids)}


@dataclass(frozen=True)
class BusinessContextCompleteness:
    """Deterministic completeness/coverage metrics for benchmarking and health."""
    n_columns: int
    n_resolved: int
    n_unresolved: int
    n_metrics: int
    n_dimensions: int
    n_kpis: int
    n_kpis_resolved: int
    n_relationships: int
    n_rules: int
    n_events: int
    n_decisions: int
    n_reasoning: int
    coverage: float
    has_narrative: bool
    traceability_complete: bool

    def to_dict(self) -> dict:
        return {
            "nColumns": self.n_columns, "nResolved": self.n_resolved,
            "nUnresolved": self.n_unresolved, "nMetrics": self.n_metrics,
            "nDimensions": self.n_dimensions, "nKpis": self.n_kpis,
            "nKpisResolved": self.n_kpis_resolved, "nRelationships": self.n_relationships,
            "nRules": self.n_rules, "nEvents": self.n_events, "nDecisions": self.n_decisions,
            "nReasoning": self.n_reasoning, "coverage": round(self.coverage, 4),
            "hasNarrative": self.has_narrative,
            "traceabilityComplete": self.traceability_complete,
        }


# ── the canonical object ─────────────────────────────────────────────────────
@dataclass(frozen=True)
class BusinessContext:
    """The one canonical, immutable Business Context Object.

    Assemble it with :func:`enterprise_knowledge.context.builder.build_business_context`; read it
    through :mod:`enterprise_knowledge.context.interfaces` views. Never mutate — it is frozen.
    """
    domain: BusinessDomain
    metrics: tuple[BusinessMetric, ...] = ()
    dimensions: tuple[BusinessDimension, ...] = ()
    kpis: tuple[BusinessKPI, ...] = ()
    relationships: tuple[BusinessRelationship, ...] = ()
    rules: tuple[BusinessRule, ...] = ()
    events: tuple[BusinessEvent, ...] = ()
    decisions: tuple[BusinessDecision, ...] = ()
    reasoning: tuple[BusinessReasoning, ...] = ()
    narrative_hint: BusinessNarrativeHint | None = None
    resolution_trace: tuple[ResolutionStep, ...] = ()
    inheritance_trace: tuple[InheritanceEntry, ...] = ()
    unresolved_columns: tuple[str, ...] = ()
    completeness: BusinessContextCompleteness | None = None

    # ── convenience (read-only) ───────────────────────────────────────────────
    @property
    def is_confident(self) -> bool:
        return self.domain.domain != "generic" and self.domain.confidence.value >= 0.45

    def metric_for(self, column: str) -> BusinessMetric | None:
        return next((m for m in self.metrics if m.column == column), None)

    def kpi_by_id(self, kpi_id: str) -> BusinessKPI | None:
        return next((k for k in self.kpis if k.id == kpi_id), None)

    def reasoning_for_kpi(self, kpi_id: str) -> BusinessReasoning | None:
        return next((r for r in self.reasoning if r.kpi_id == kpi_id), None)

    def to_dict(self) -> dict:
        return {
            "domain": self.domain.to_dict(),
            "metrics": [m.to_dict() for m in self.metrics],
            "dimensions": [d.to_dict() for d in self.dimensions],
            "kpis": [k.to_dict() for k in self.kpis],
            "relationships": [r.to_dict() for r in self.relationships],
            "rules": [r.to_dict() for r in self.rules],
            "events": [e.to_dict() for e in self.events],
            "decisions": [d.to_dict() for d in self.decisions],
            "reasoning": [r.to_dict() for r in self.reasoning],
            "narrativeHint": self.narrative_hint.to_dict() if self.narrative_hint else None,
            "resolutionTrace": [s.to_dict() for s in self.resolution_trace],
            "inheritanceTrace": [i.to_dict() for i in self.inheritance_trace],
            "unresolvedColumns": list(self.unresolved_columns),
            "completeness": self.completeness.to_dict() if self.completeness else None,
        }

    def fingerprint(self) -> str:
        """A stable content hash of the whole object — determinism is proven by equality of two
        independently-built contexts' fingerprints."""
        blob = json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()
