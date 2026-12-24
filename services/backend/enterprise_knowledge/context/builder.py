"""
Business Context Builder (Phase 54A).

``build_business_context(columns, …)`` turns a resolved schema into the single canonical
:class:`BusinessContext`. It is a **read-only** assembler:

  * it calls the existing resolver (``resolve`` / ``resolve_with_store``) — it does not change how
    resolution works;
  * it lifts authored knowledge from the chosen pack **verbatim** (KPIs, reasoning, rules,
    relationships, events, narratives) — it computes nothing and scores nothing;
  * it never mutates the pack, the profile, or anything in the store;
  * it emits an immutable, deterministic object (no clocks, no randomness, authored/caller order).

No consumers are wired here (Phase 54A is infrastructure only). The object is designed so that a
future recommendation can be explained entirely from the lineage it carries.
"""

from __future__ import annotations

from ..embedding import default_provider
from ..loader import KnowledgePack, KnowledgeStore, get_store
from ..models import KnowledgeProfile
from ..api import resolve as _resolve_process
from ..api import resolve_with_store as _resolve_with_store
from ..models import SchemaColumn, SchemaInput
from .models import (
    BusinessConfidence, BusinessContext, BusinessContextCompleteness, BusinessDecision,
    BusinessDimension, BusinessDomain, BusinessEvent, BusinessKPI, BusinessLineage,
    BusinessMetric, BusinessNarrativeHint, BusinessReasoning, BusinessRelationship,
    BusinessRule, InheritanceEntry, ResolutionStep,
)


# ── small, total helpers (no heuristics) ─────────────────────────────────────
def _s(d: dict, key: str) -> str:
    v = d.get(key, "")
    return v if isinstance(v, str) else ("" if v is None else str(v))


def _tup(d: dict, key: str) -> tuple[str, ...]:
    v = d.get(key, [])
    if isinstance(v, (list, tuple)):
        return tuple(str(x) for x in v)
    return ()


def _reasoning_for_kpi(k: dict, pack_key: str) -> BusinessReasoning:
    kid = _s(k, "id")
    cid = k.get("concept")
    cid = str(cid) if cid is not None else None
    lineage = BusinessLineage(knowledge_pack=pack_key, concept_id=cid, kpi_id=kid,
                              reasoning_ref=kid, source_module="")
    return BusinessReasoning(
        kpi_id=kid, concept_id=cid,
        business_meaning=_s(k, "business_meaning"),
        operational_meaning=_s(k, "operational_meaning"),
        typical_causes=_s(k, "typical_causes"),
        business_impact=_s(k, "business_impact"),
        executive_decision=_s(k, "executive_decision"),
        leading_indicators=_tup(k, "leading_indicators"),
        lagging_indicators=_tup(k, "lagging_indicators"),
        related_kpis=_tup(k, "related_kpis"),
        narrative_trigger=_s(k, "narrative_trigger"),
        lineage=lineage,
    )


def _empty_context(org: str) -> BusinessContext:
    dom = BusinessDomain(
        org=org, business_unit="", domain="generic", label="Business Performance",
        confidence=BusinessConfidence(0.0, "domain_resolution", ""),
        embedding_active=default_provider().available)
    completeness = BusinessContextCompleteness(
        n_columns=0, n_resolved=0, n_unresolved=0, n_metrics=0, n_dimensions=0, n_kpis=0,
        n_kpis_resolved=0, n_relationships=0, n_rules=0, n_events=0, n_decisions=0, n_reasoning=0,
        coverage=0.0, has_narrative=False, traceability_complete=True)
    return BusinessContext(domain=dom, completeness=completeness)


def build_business_context(columns: list[str], *, tables: list[str] | None = None,
                           roles: dict[str, str] | None = None, org: str = "generic",
                           store: KnowledgeStore | None = None) -> BusinessContext:
    """Build the canonical, immutable :class:`BusinessContext` for a schema.

    ``store`` — resolve against an explicit store (authoring / test path). Omitted → the
    process-wide gated store (the live path). Either way, nothing is mutated.
    """
    if store is not None:
        profile = _resolve_with_store(
            SchemaInput(columns=[SchemaColumn(name=c, role=(roles or {}).get(c)) for c in columns],
                        tables=tables or [], org=org),
            store)
        get_pack = lambda o, b: store.get(o, b)
    else:
        profile = _resolve_process(
            SchemaInput(columns=[SchemaColumn(name=c, role=(roles or {}).get(c)) for c in columns],
                        tables=tables or [], org=org))
        _st = get_store()
        get_pack = lambda o, b: _st.get(o, b)

    # A "generic" domain is the resolver's low-confidence fallback: it may still carry a best-guess
    # business_unit, but the live path applies NO domain profile in that case — so the context is
    # empty/generic too (no guessed business metadata attributed). Mirrors runtime semantics exactly.
    if profile.domain == "generic" or not profile.business_unit:
        return _empty_context(org)
    pack = get_pack(profile.org, profile.business_unit)
    if pack is None:
        return _empty_context(org)

    return _assemble(profile, pack)


def _assemble(profile: KnowledgeProfile, pack: KnowledgePack) -> BusinessContext:
    pack_key = pack.key
    concepts = pack.concepts

    # ── resolved concept set + per-column resolution trace (caller order) ─────
    resolved_concept_ids: set[str] = set()
    trace: list[ResolutionStep] = []
    unresolved: list[str] = []
    for m in profile.mappings:
        trace.append(ResolutionStep(
            column=m.column, resolved=m.resolved, concept_id=m.concept_id,
            concept_role=m.concept_role, method=m.method, matched=m.matched,
            confidence=m.confidence, reason=m.reason))
        if m.resolved and m.concept_id:
            resolved_concept_ids.add(m.concept_id)
        else:
            unresolved.append(m.column)

    # ── authored knowledge indexes (verbatim; authored file order preserved) ──
    reasoning_by_kpi: dict[str, BusinessReasoning] = {}
    reasoning_by_concept: dict[str, BusinessReasoning] = {}
    kpi_id_by_concept: dict[str, str] = {}
    reasoning_list: list[BusinessReasoning] = []
    for k in pack.kpis:
        r = _reasoning_for_kpi(k, pack_key)
        reasoning_list.append(r)
        reasoning_by_kpi[r.kpi_id] = r
        if r.concept_id is not None:
            reasoning_by_concept.setdefault(r.concept_id, r)
            kpi_id_by_concept.setdefault(r.concept_id, r.kpi_id)

    # rules / relationships touching each concept — for per-metric lineage.
    rules_by_concept: dict[str, list[str]] = {}
    for br in pack.business_rules:
        cid = br.get("concept")
        if cid is not None:
            rules_by_concept.setdefault(str(cid), []).append(_s(br, "id"))
    rels_by_concept: dict[str, list[str]] = {}
    for rel in pack.relationships:
        f, t = str(rel.get("from", "")), str(rel.get("to", ""))
        rid = f"{f}->{t}"
        if f:
            rels_by_concept.setdefault(f, []).append(rid)
        if t:
            rels_by_concept.setdefault(t, []).append(rid)

    dim_hierarchy: dict[str, tuple[str, ...]] = {}
    for dim in pack.dimensions:
        cid = dim.get("concept")
        if cid is not None:
            dim_hierarchy.setdefault(str(cid), _tup(dim, "hierarchy"))

    # ── metrics + dimensions (caller order, from resolved mappings) ───────────
    metrics: list[BusinessMetric] = []
    dimensions: list[BusinessDimension] = []
    for m in profile.mappings:
        if not (m.resolved and m.concept_id):
            continue
        c = concepts.get(m.concept_id)
        if c is None:
            continue
        conf = BusinessConfidence(m.confidence, m.method, pack_key)
        lineage = BusinessLineage(
            knowledge_pack=pack_key, source_module=c.source_module, concept_id=c.id,
            kpi_id=kpi_id_by_concept.get(c.id),
            relationship_ids=tuple(rels_by_concept.get(c.id, ())),
            rule_ids=tuple(rules_by_concept.get(c.id, ())),
            resolution_method=m.method, matched=m.matched,
            reasoning_ref=kpi_id_by_concept.get(c.id), confidence=m.confidence)
        if c.entity_type == "measure":
            metrics.append(BusinessMetric(
                column=m.column, concept_id=c.id, name=c.name, concept_role=c.concept_role,
                entity_type=c.entity_type, unit=c.unit, aggregation=c.aggregation,
                polarity=c.polarity, importance=c.importance, confidence=conf,
                kpi_id=kpi_id_by_concept.get(c.id),
                reasoning=reasoning_by_concept.get(c.id), lineage=lineage))
        else:
            dimensions.append(BusinessDimension(
                column=m.column, concept_id=c.id, name=c.name, concept_role=c.concept_role,
                entity_type=c.entity_type, hierarchy=dim_hierarchy.get(c.id, ()),
                confidence=conf, lineage=lineage))

    # ── KPIs (all authored; flagged resolved-in-schema) ───────────────────────
    kpis: list[BusinessKPI] = []
    n_kpis_resolved = 0
    for k in pack.kpis:
        kid = _s(k, "id")
        cid = k.get("concept")
        cid = str(cid) if cid is not None else None
        resolved_here = cid is not None and cid in resolved_concept_ids
        if resolved_here:
            n_kpis_resolved += 1
        lineage = BusinessLineage(
            knowledge_pack=pack_key, concept_id=cid, kpi_id=kid,
            source_module=(concepts[cid].source_module if cid in concepts else ""),
            rule_ids=tuple(rules_by_concept.get(cid, ())) if cid else (),
            relationship_ids=tuple(rels_by_concept.get(cid, ())) if cid else (),
            reasoning_ref=kid, confidence=(1.0 if resolved_here else None))
        kpis.append(BusinessKPI(
            id=kid, name=_s(k, "name"), concept_id=cid, direction=_s(k, "direction"),
            format=_s(k, "format"), resolved_in_schema=resolved_here,
            expected_units=_s(k, "expected_units"), expected_range=_s(k, "expected_range"),
            impossible_values=_s(k, "impossible_values"),
            missing_value_rule=_s(k, "missing_value_rule"), anomaly_rule=_s(k, "anomaly_rule"),
            related_dimensions=_tup(k, "related_dimensions"),
            reasoning=reasoning_by_kpi.get(kid), lineage=lineage))

    # ── relationships (all authored; endpoints flagged resolved) ──────────────
    relationships: list[BusinessRelationship] = []
    for rel in pack.relationships:
        f, t = str(rel.get("from", "")), str(rel.get("to", ""))
        lineage = BusinessLineage(
            knowledge_pack=pack_key, relationship_ids=(f"{f}->{t}",),
            concept_id=f or None, source_module="")
        relationships.append(BusinessRelationship(
            from_concept=f, to_concept=t, type=_s(rel, "type"),
            description=_s(rel, "description"),
            from_resolved=f in resolved_concept_ids, to_resolved=t in resolved_concept_ids,
            lineage=lineage))

    # ── rules ─────────────────────────────────────────────────────────────────
    rules: list[BusinessRule] = []
    for br in pack.business_rules:
        cid = br.get("concept")
        cid = str(cid) if cid is not None else None
        rid = _s(br, "id")
        lineage = BusinessLineage(knowledge_pack=pack_key, concept_id=cid, rule_ids=(rid,),
                                  source_module="")
        rules.append(BusinessRule(id=rid, concept_id=cid, severity=_s(br, "severity"),
                                  message=_s(br, "message"), lineage=lineage))

    # ── events + decisions (verbatim lift; decisions never generated) ─────────
    events: list[BusinessEvent] = []
    decisions: list[BusinessDecision] = []
    narr = pack.narratives if isinstance(pack.narratives, dict) else {}
    for ev in narr.get("business_events", []) if isinstance(narr.get("business_events"), list) else []:
        if not isinstance(ev, dict):
            continue
        eid = _s(ev, "id")
        affected = _tup(ev, "affected_kpis")
        recs = _tup(ev, "recommended_decisions")
        lineage = BusinessLineage(knowledge_pack=pack_key, event_id=eid,
                                  decision_source=f"event:{eid}", source_module="")
        events.append(BusinessEvent(
            id=eid, trigger=_s(ev, "trigger"), severity=_s(ev, "severity"),
            affected_kpis=affected, expected_narrative=_s(ev, "expected_narrative"),
            recommended_decisions=recs, lineage=lineage))
        for rec in recs:
            decisions.append(BusinessDecision(
                decision=rec, trigger=_s(ev, "trigger"), source_event=eid,
                lineage=BusinessLineage(knowledge_pack=pack_key, event_id=eid,
                                        decision_source=f"event:{eid}", source_module="")))

    # authored executive decisions from KPIs (with their narrative trigger).
    # Supports both field naming conventions used across pack generations:
    #   "executive_decision": "<string>"  — newer packs (singular, one decision)
    #   "executive_decisions": [...]      — older packs (plural list, multiple decisions)
    # Singular takes priority; plural list generates one BusinessDecision per item.
    for k in pack.kpis:
        kid = _s(k, "id")
        cid = k.get("concept")
        cid = str(cid) if cid is not None else None
        trigger = _s(k, "narrative_trigger")
        confident = 1.0 if (cid and cid in resolved_concept_ids) else None

        dec_singular = _s(k, "executive_decision")
        if dec_singular:
            dec_items = [dec_singular]
        else:
            raw = k.get("executive_decisions")
            dec_items = [str(d) for d in raw if isinstance(d, str) and str(d).strip()] \
                if isinstance(raw, list) else []

        for dec in dec_items:
            if not dec.strip():
                continue
            decisions.append(BusinessDecision(
                decision=dec, trigger=trigger, source_kpi=kid,
                confidence=confident,
                lineage=BusinessLineage(knowledge_pack=pack_key, kpi_id=kid, concept_id=cid,
                                        decision_source=f"kpi:{kid}", reasoning_ref=kid,
                                        source_module="")))

    # ── narrative hint (verbatim pass-through) ────────────────────────────────
    templates = narr.get("templates", {})
    templates_pairs = tuple((str(k), str(v)) for k, v in templates.items()) \
        if isinstance(templates, dict) else ()
    narrative_hint = BusinessNarrativeHint(
        subject_singular=_s(narr, "subject_singular"), subject_plural=_s(narr, "subject_plural"),
        metric_noun=_s(narr, "metric_noun"), actor_terms=_tup(narr, "actor_terms"),
        motifs=_tup(narr, "motifs"), templates=templates_pairs,
        lineage=BusinessLineage(knowledge_pack=pack_key, source_module="")) if narr else None

    # ── inheritance trace (module → concept ids, deterministic) ───────────────
    by_module: dict[str, list[str]] = {}
    for cid, c in concepts.items():
        by_module.setdefault(c.source_module or "own", []).append(cid)
    inheritance_trace = tuple(
        InheritanceEntry(module=mod, concept_ids=tuple(sorted(by_module[mod])))
        for mod in sorted(by_module))

    # ── domain ────────────────────────────────────────────────────────────────
    version = pack.meta.get("version") if isinstance(pack.meta, dict) else None
    domain = BusinessDomain(
        org=pack.org, business_unit=pack.business_unit, domain=profile.domain, label=profile.label,
        confidence=BusinessConfidence(profile.confidence, "domain_resolution", pack_key),
        signals=tuple(profile.signals or ()), inherits=tuple(pack.inherits),
        knowledge_source=f"{pack_key}@{version}" if version else pack_key,
        validation_status=pack.status, embedding_active=default_provider().available)

    # ── completeness (deterministic) ──────────────────────────────────────────
    all_objs_traced = (
        all(m.lineage is not None for m in metrics)
        and all(d.lineage is not None for d in dimensions)
        and all(k.lineage is not None for k in kpis)
        and all(r.lineage is not None for r in relationships)
        and all(r.lineage is not None for r in rules)
        and all(e.lineage is not None for e in events)
        and all(dc.lineage is not None for dc in decisions))
    n_cols = len(profile.mappings)
    n_res = sum(1 for m in profile.mappings if m.resolved)
    completeness = BusinessContextCompleteness(
        n_columns=n_cols, n_resolved=n_res, n_unresolved=n_cols - n_res,
        n_metrics=len(metrics), n_dimensions=len(dimensions), n_kpis=len(kpis),
        n_kpis_resolved=n_kpis_resolved, n_relationships=len(relationships), n_rules=len(rules),
        n_events=len(events), n_decisions=len(decisions), n_reasoning=len(reasoning_list),
        coverage=(round(n_res / n_cols, 4) if n_cols else 0.0),
        has_narrative=narrative_hint is not None, traceability_complete=all_objs_traced)

    return BusinessContext(
        domain=domain, metrics=tuple(metrics), dimensions=tuple(dimensions), kpis=tuple(kpis),
        relationships=tuple(relationships), rules=tuple(rules), events=tuple(events),
        decisions=tuple(decisions), reasoning=tuple(reasoning_list), narrative_hint=narrative_hint,
        resolution_trace=tuple(trace), inheritance_trace=inheritance_trace,
        unresolved_columns=tuple(unresolved), completeness=completeness)
