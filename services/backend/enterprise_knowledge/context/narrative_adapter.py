"""
Narrative Intelligence Adapter (Phase 54B).

A dedicated, **read-only** adapter that exposes the Phase 54A :class:`BusinessContext` to Narrative
Authority in a narrative-shaped form — *without Narrative Authority ever seeing BusinessContext
internals*. It sits between Narrative Authority and the Narrative Graph:

    Narrative Authority → Business Context Adapter → Narrative Graph → Narrative

Contract (do not weaken):
  * **Exposes only authored knowledge.** Every field is lifted from the BusinessContext (which itself
    lifted it verbatim from the knowledge pack). The adapter **generates no reasoning**, injects no
    template, runs no heuristic, calls no LLM, and computes no score.
  * **Additive & unwired.** Phase 54B changes no narrative wording, ordering, governance or scoring.
    Nothing here is called by the live narrative path yet.
  * **Disable = identical.** When the adapter is disabled (default), every accessor returns
    ``None``/empty, so a future consumer that guards on ``adapter.is_available`` behaves exactly as
    today. Enablement is an explicit gate (``EKL_NARRATIVE_ADAPTER`` env or ``force_enabled=``).
  * **Immutable & deterministic.** All DTOs are frozen tuples-of-primitives; ``fingerprint()`` is a
    stable content hash.
  * **Traceable.** Every exposed element carries a ``lineage`` dict (knowledge pack, concept, rule,
    reasoning, decision, confidence) so a narrative built from it is fully explainable.

Narrative Authority requests typed context objects — ``BusinessDomainContext``,
``BusinessKPIContext``, ``BusinessReasoningContext``, ``BusinessRuleContext``,
``BusinessRelationshipContext``, ``BusinessNarrativeHints``, ``ExplainabilityContext`` — and never
imports :mod:`enterprise_knowledge.context.models`.
"""

from __future__ import annotations

import hashlib
import json
import os
from contextlib import contextmanager
from dataclasses import dataclass

from .builder import build_business_context
from .models import BusinessContext, BusinessLineage


# ── enablement gate ──────────────────────────────────────────────────────────
_TRUTHY = {"1", "on", "true", "yes", "enabled"}
_ENV_VAR = "EKL_NARRATIVE_ADAPTER"


def adapter_enabled() -> bool:
    """The default runtime switch. Off unless ``EKL_NARRATIVE_ADAPTER`` is explicitly truthy —
    so with no configuration the narrative path is untouched (byte-identical)."""
    return os.environ.get(_ENV_VAR, "").strip().lower() in _TRUTHY


@contextmanager
def narrative_adapter_enabled():
    """Phase A hardening — scope ``EKL_NARRATIVE_ADAPTER`` to a ``with`` block instead of mutating
    it permanently. Same save/set/restore pattern as ``enterprise_knowledge.evaluation.benchmark.
    _ekl_enabled`` (that helper's own docstring precedent for this exact problem, applied here for
    the first time to this flag).

    Preserves the previous value (whatever it was, including unset) and restores it in a ``finally``
    block, so the flag is exception-safe and nested-safe: an inner call's restore puts back exactly
    what the outer call had set, never clobbering it with "unset". Callers that need the adapter on
    for the duration of one operation (``qa_engine.runner.run_full``, ``knowledge_audit.
    fallback_check``) should use this instead of `os.environ[...] = "true"`, which never restores
    and silently changes behavior for every later caller sharing the same process."""
    prev = os.environ.get(_ENV_VAR)
    os.environ[_ENV_VAR] = "true"
    try:
        yield
    finally:
        if prev is None:
            os.environ.pop(_ENV_VAR, None)
        else:
            os.environ[_ENV_VAR] = prev


def _lin(lineage: BusinessLineage | None) -> dict:
    return lineage.to_dict() if lineage is not None else {}


# ── narrative-shaped DTOs (self-contained; no BusinessContext types leak out) ─
@dataclass(frozen=True)
class BusinessDomainContext:
    domain: str
    label: str
    confidence: float
    confidence_method: str
    knowledge_source: str
    validation_status: str
    inherits: tuple[str, ...]
    embedding_active: bool
    signals: tuple[str, ...]
    lineage: dict

    def to_dict(self) -> dict:
        return {
            "domain": self.domain, "label": self.label,
            "confidence": round(self.confidence, 4), "confidenceMethod": self.confidence_method,
            "knowledgeSource": self.knowledge_source, "validationStatus": self.validation_status,
            "inherits": list(self.inherits), "embeddingActive": self.embedding_active,
            "signals": list(self.signals), "lineage": self.lineage,
        }


@dataclass(frozen=True)
class BusinessKPIContext:
    id: str
    name: str
    concept_id: str | None
    direction: str
    format: str
    resolved_in_schema: bool
    expected_units: str
    expected_range: str
    impossible_values: str
    missing_value_rule: str
    anomaly_rule: str
    related_dimensions: tuple[str, ...]
    reasoning_ref: str | None
    lineage: dict

    def to_dict(self) -> dict:
        return {
            "id": self.id, "name": self.name, "conceptId": self.concept_id,
            "direction": self.direction, "format": self.format,
            "resolvedInSchema": self.resolved_in_schema,
            "expectedUnits": self.expected_units, "expectedRange": self.expected_range,
            "impossibleValues": self.impossible_values,
            "missingValueRule": self.missing_value_rule, "anomalyRule": self.anomaly_rule,
            "relatedDimensions": list(self.related_dimensions),
            "reasoningRef": self.reasoning_ref, "lineage": self.lineage,
        }


@dataclass(frozen=True)
class BusinessReasoningContext:
    kpi_id: str
    concept_id: str | None
    business_meaning: str
    operational_meaning: str
    typical_causes: str
    business_impact: str
    executive_decision: str
    leading_indicators: tuple[str, ...]
    lagging_indicators: tuple[str, ...]
    related_kpis: tuple[str, ...]
    narrative_trigger: str
    lineage: dict

    def to_dict(self) -> dict:
        return {
            "kpiId": self.kpi_id, "conceptId": self.concept_id,
            "businessMeaning": self.business_meaning,
            "operationalMeaning": self.operational_meaning,
            "typicalCauses": self.typical_causes, "businessImpact": self.business_impact,
            "executiveDecision": self.executive_decision,
            "leadingIndicators": list(self.leading_indicators),
            "laggingIndicators": list(self.lagging_indicators),
            "relatedKpis": list(self.related_kpis), "narrativeTrigger": self.narrative_trigger,
            "lineage": self.lineage,
        }


@dataclass(frozen=True)
class BusinessRuleContext:
    id: str
    concept_id: str | None
    severity: str
    message: str
    lineage: dict

    def to_dict(self) -> dict:
        return {"id": self.id, "conceptId": self.concept_id, "severity": self.severity,
                "message": self.message, "lineage": self.lineage}


@dataclass(frozen=True)
class BusinessRelationshipContext:
    from_concept: str
    to_concept: str
    type: str
    description: str
    from_resolved: bool
    to_resolved: bool
    lineage: dict

    def to_dict(self) -> dict:
        return {"from": self.from_concept, "to": self.to_concept, "type": self.type,
                "description": self.description, "fromResolved": self.from_resolved,
                "toResolved": self.to_resolved, "lineage": self.lineage}


@dataclass(frozen=True)
class BusinessDecisionContext:
    decision: str
    trigger: str
    source_kpi: str | None
    source_event: str | None
    confidence: float | None
    lineage: dict

    def to_dict(self) -> dict:
        return {"decision": self.decision, "trigger": self.trigger, "sourceKpi": self.source_kpi,
                "sourceEvent": self.source_event,
                "confidence": (round(self.confidence, 4) if self.confidence is not None else None),
                "lineage": self.lineage}


@dataclass(frozen=True)
class BusinessNarrativeHints:
    subject_singular: str
    subject_plural: str
    metric_noun: str
    actor_terms: tuple[str, ...]
    motifs: tuple[str, ...]
    templates: tuple[tuple[str, str], ...]
    lineage: dict

    def to_dict(self) -> dict:
        return {"subjectSingular": self.subject_singular, "subjectPlural": self.subject_plural,
                "metricNoun": self.metric_noun, "actorTerms": list(self.actor_terms),
                "motifs": list(self.motifs), "templates": {k: v for k, v in self.templates},
                "lineage": self.lineage}


@dataclass(frozen=True)
class ExplainabilityContext:
    domain_confidence: float
    embedding_active: bool
    resolution_trace: tuple[dict, ...]
    inheritance_trace: tuple[dict, ...]
    unresolved_columns: tuple[str, ...]
    lineage_index: tuple[tuple[str, dict], ...]

    def to_dict(self) -> dict:
        return {"domainConfidence": round(self.domain_confidence, 4),
                "embeddingActive": self.embedding_active,
                "resolutionTrace": list(self.resolution_trace),
                "inheritanceTrace": list(self.inheritance_trace),
                "unresolvedColumns": list(self.unresolved_columns),
                "lineageIndex": {k: v for k, v in self.lineage_index}}


# ── the adapter ──────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class NarrativeIntelligenceAdapter:
    """Read-only, narrative-facing view over one :class:`BusinessContext`.

    Construct via :func:`narrative_adapter_for` or :func:`narrative_adapter_from_context`. When
    ``enabled`` is False (the default gate), every accessor is inert and ``is_available`` is False —
    a consumer guarding on ``is_available`` gets today's behaviour exactly.
    """
    _context: BusinessContext | None
    enabled: bool

    # — availability —
    @property
    def is_available(self) -> bool:
        """True only when enabled, a context exists, and the domain resolved confidently."""
        return bool(self.enabled and self._context is not None and self._context.is_confident)

    def confidence(self) -> float:
        if not self.is_available:
            return 0.0
        return self._context.domain.confidence.value

    # — BusinessDomainContext —
    def business_domain(self) -> BusinessDomainContext | None:
        if not self.is_available:
            return None
        d = self._context.domain
        pack_key = f"{d.org}/{d.business_unit}"
        return BusinessDomainContext(
            domain=d.domain, label=d.label, confidence=d.confidence.value,
            confidence_method=d.confidence.method, knowledge_source=d.knowledge_source,
            validation_status=d.validation_status, inherits=d.inherits,
            embedding_active=d.embedding_active, signals=d.signals,
            lineage={"knowledgePack": pack_key, "knowledgeSource": d.knowledge_source,
                     "validationStatus": d.validation_status,
                     "confidence": round(d.confidence.value, 4)})

    # — BusinessKPIContext —
    def resolved_kpis(self, *, only_resolved: bool = True) -> tuple[BusinessKPIContext, ...]:
        if not self.is_available:
            return ()
        return tuple(
            BusinessKPIContext(
                id=k.id, name=k.name, concept_id=k.concept_id, direction=k.direction,
                format=k.format, resolved_in_schema=k.resolved_in_schema,
                expected_units=k.expected_units, expected_range=k.expected_range,
                impossible_values=k.impossible_values, missing_value_rule=k.missing_value_rule,
                anomaly_rule=k.anomaly_rule, related_dimensions=k.related_dimensions,
                reasoning_ref=(k.reasoning.kpi_id if k.reasoning else None), lineage=_lin(k.lineage))
            for k in self._context.kpis if (k.resolved_in_schema or not only_resolved))

    # — BusinessReasoningContext (executive reasoning) —
    def executive_reasoning(self, *, only_resolved: bool = True) -> tuple[BusinessReasoningContext, ...]:
        if not self.is_available:
            return ()
        resolved_ids = {k.id for k in self._context.kpis if k.resolved_in_schema}
        return tuple(
            BusinessReasoningContext(
                kpi_id=r.kpi_id, concept_id=r.concept_id, business_meaning=r.business_meaning,
                operational_meaning=r.operational_meaning, typical_causes=r.typical_causes,
                business_impact=r.business_impact, executive_decision=r.executive_decision,
                leading_indicators=r.leading_indicators, lagging_indicators=r.lagging_indicators,
                related_kpis=r.related_kpis, narrative_trigger=r.narrative_trigger,
                lineage=_lin(r.lineage))
            for r in self._context.reasoning if (r.kpi_id in resolved_ids or not only_resolved))

    # — BusinessRuleContext —
    def business_rules(self) -> tuple[BusinessRuleContext, ...]:
        if not self.is_available:
            return ()
        return tuple(
            BusinessRuleContext(id=r.id, concept_id=r.concept_id, severity=r.severity,
                                message=r.message, lineage=_lin(r.lineage))
            for r in self._context.rules)

    # — BusinessRelationshipContext —
    def relationships(self, *, only_resolved: bool = False) -> tuple[BusinessRelationshipContext, ...]:
        if not self.is_available:
            return ()
        return tuple(
            BusinessRelationshipContext(
                from_concept=r.from_concept, to_concept=r.to_concept, type=r.type,
                description=r.description, from_resolved=r.from_resolved, to_resolved=r.to_resolved,
                lineage=_lin(r.lineage))
            for r in self._context.relationships
            if (not only_resolved or r.from_resolved or r.to_resolved))

    # — BusinessNarrativeHints (authored templates only — never injected) —
    def narrative_hints(self) -> BusinessNarrativeHints | None:
        if not self.is_available or self._context.narrative_hint is None:
            return None
        h = self._context.narrative_hint
        return BusinessNarrativeHints(
            subject_singular=h.subject_singular, subject_plural=h.subject_plural,
            metric_noun=h.metric_noun, actor_terms=h.actor_terms, motifs=h.motifs,
            templates=h.templates, lineage=_lin(h.lineage))

    # — Executive decisions (authored; lifted verbatim) —
    def executive_decisions(self) -> tuple[BusinessDecisionContext, ...]:
        if not self.is_available:
            return ()
        return tuple(
            BusinessDecisionContext(
                decision=d.decision, trigger=d.trigger, source_kpi=d.source_kpi,
                source_event=d.source_event, confidence=d.confidence, lineage=_lin(d.lineage))
            for d in self._context.decisions)

    # — ExplainabilityContext —
    def explainability(self) -> ExplainabilityContext | None:
        if not self.is_available:
            return None
        c = self._context
        lineage_index: list[tuple[str, dict]] = []
        for m in c.metrics:
            lineage_index.append((f"metric:{m.column}", _lin(m.lineage)))
        for d in c.dimensions:
            lineage_index.append((f"dimension:{d.column}", _lin(d.lineage)))
        for k in c.kpis:
            lineage_index.append((f"kpi:{k.id}", _lin(k.lineage)))
        return ExplainabilityContext(
            domain_confidence=c.domain.confidence.value, embedding_active=c.domain.embedding_active,
            resolution_trace=tuple(s.to_dict() for s in c.resolution_trace),
            inheritance_trace=tuple(i.to_dict() for i in c.inheritance_trace),
            unresolved_columns=c.unresolved_columns, lineage_index=tuple(lineage_index))

    # — serialization / determinism —
    def to_dict(self) -> dict:
        if not self.is_available:
            return {"available": False, "enabled": self.enabled}
        dom = self.business_domain()
        hints = self.narrative_hints()
        expl = self.explainability()
        return {
            "available": True, "enabled": self.enabled,
            "businessDomain": dom.to_dict() if dom else None,
            "resolvedKpis": [k.to_dict() for k in self.resolved_kpis()],
            "executiveReasoning": [r.to_dict() for r in self.executive_reasoning()],
            "businessRules": [r.to_dict() for r in self.business_rules()],
            "relationships": [r.to_dict() for r in self.relationships()],
            "narrativeHints": hints.to_dict() if hints else None,
            "executiveDecisions": [d.to_dict() for d in self.executive_decisions()],
            "explainability": expl.to_dict() if expl else None,
        }

    def fingerprint(self) -> str:
        blob = json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()


# ── factories ────────────────────────────────────────────────────────────────
def disabled_adapter() -> NarrativeIntelligenceAdapter:
    """A permanently-inert adapter — the byte-identical fallback."""
    return NarrativeIntelligenceAdapter(_context=None, enabled=False)


def narrative_adapter_from_context(context: BusinessContext | None, *,
                                   enabled: bool = True) -> NarrativeIntelligenceAdapter:
    """Wrap an already-built context (the cheap path when a consumer already has one)."""
    return NarrativeIntelligenceAdapter(_context=context, enabled=enabled)


def narrative_adapter_for(columns: list[str], *, tables: list[str] | None = None,
                          roles: dict[str, str] | None = None, org: str = "generic",
                          store=None, force_enabled: bool | None = None) -> NarrativeIntelligenceAdapter:
    """Build the adapter for a schema. Honours the ``EKL_NARRATIVE_ADAPTER`` gate unless
    ``force_enabled`` is given. When disabled, returns an inert adapter and does **not** even build
    a context — zero cost, zero behaviour change."""
    enabled = adapter_enabled() if force_enabled is None else force_enabled
    if not enabled:
        return disabled_adapter()
    ctx = build_business_context(columns, tables=tables, roles=roles, org=org, store=store)
    return NarrativeIntelligenceAdapter(_context=ctx, enabled=True)
