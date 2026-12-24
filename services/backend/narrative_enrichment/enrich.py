"""
Phase 55A / 55B / 55C / 55D / 55E / 55F — Narrative, Decision, StoryPlan, Dashboard, and Memo Enrichment.

The **first** phase in which the Enterprise Knowledge Layer is allowed to influence runtime
narrative *wording* (55A / 55B) and decision *rationale* (55C). It consumes the read-only Phase
54B Narrative Adapter (which itself exposes the Phase 54A Business Context) and uses the authored
business semantics to enrich canonical wording — nothing else.

Contract (do not weaken):
  * **Scoped & bounded.** Enrichment fires **only when the primary metric resolves to an authored KPI
    in the pack**. It then adds *that one metric's* authored meaning plus the decision / rules /
    relationships keyed directly to it — a handful of bullets, not the whole pack. When the primary
    metric is not authored, nothing is enriched (safe, honest).
  * **Metric resolution (55A + 55B, in priority order):**
    1. **Name match (55A):** exact case-insensitive equality with the authored KPI name — fires when
       the metric is the friendly name (e.g. ``"Customer Retention"``).
    2. **Concept match (55B):** normalised equality of the metric with the KPI's ``concept_id``
       (underscores replaced by spaces, lowercased) — fires when the metric is a raw column name
       (e.g. ``"customer_retention_rate"``).  Only KPIs that *resolved in the schema* are tested
       (``resolved_kpis()`` default), so enrichment stays scoped to concepts present in the data.
  * **Additive wording only.** Narrative enrichment (55A / 55B) *appends* authored, **definitional**
    semantics to ``rationale`` (after the evidence bullets) and appends one clause to
    ``executive_position``. Decision enrichment (55C) appends one authored clause to
    ``recommended_option.rationale`` (only for sufficient packages, idempotent) and attaches a
    ``decision_enrichment`` block. StoryPlan enrichment (55D) attaches a ``story_enrichment``
    metadata block only — beat ordering, focal beats, archetypes, rhythm and all beat wording are
    never changed; ``enrichedFields`` is always empty. Dashboard enrichment (55E) attaches a
    ``dashboardEnrichment`` metadata block only — widgets, layout, KPIs, charts, filters and
    quality scores are never changed; ``enrichedFields`` is always empty. Memo enrichment (55F)
    attaches a ``memoEnrichment`` metadata block only — executive summary, highlights,
    recommendations, outlook, sections and metrics are never changed; ``enrichedFields`` is always
    empty. No evidence sentence, number, score, archetype, headline, decision choice, confidence,
    recommendation ordering or evidence ordering is ever changed.
  * **Definitional, never a data claim.** Only authored *meaning* — what a KPI / rule / relationship
    *is* — is injected, never a claim about the current dataset's direction or magnitude. No
    unsupported statement about the data can be introduced. Numerical evidence always dominates.
  * **Deterministic.** Authored order; fixed caps; no scoring, no fuzzy matching, no heuristics, no
    LLM, no clock, no randomness. Two runs over the same adapter are byte-identical.
  * **Disabled = identical.** Adapter absent / disabled / low-confidence, or an unauthored primary
    metric → the input is returned untouched → byte-identical to the pre-55A / pre-55C output.

Priority ordering (made literal): **Evidence > Governance > Business Context > generic templates.**
The evidence-derived rationale stays *first*; every authored bullet is appended after it and is
explicitly sourced. Governance's archetype / headline / decision / confidence are computed upstream
and are only read here.

The module is duck-typed on the adapter's public interfaces and imports nothing from
``enterprise_knowledge`` — it cannot mutate the context, the resolution or any surface.
"""

from __future__ import annotations

import dataclasses as _dataclasses

# Fixed display caps keep the enriched narrative crisp (deterministic policy, applied in authored
# order — never a data-dependent choice).
_MAX_DECISIONS = 2
_MAX_RULES = 2
_MAX_RELS = 2

# Prefixes make every authored fragment clearly sourced (definitional, not an evidence claim) and
# are what the benchmark counts as business-terminology enrichment.
_MEANING = "Business meaning — "
_DECISION = "Business decision — "
_RULE = "Business rule — "
_REL = "Known relationship — "


def _available(adapter) -> bool:
    """The one gate: an adapter that exists and resolved confidently (Phase 54B ``is_available``)."""
    return adapter is not None and bool(getattr(adapter, "is_available", False))


def _clean(text) -> str:
    return str(text or "").strip()


def _normalize(s: str) -> str:
    """Canonical match token: lowercase + underscores→spaces.

    Maps both ``"customer_retention_rate"`` (column name) and ``"Customer Retention Rate"``
    (titled phrase) to ``"customer retention rate"`` so concept_id equality is metric-form
    agnostic. Used only in ``_primary()`` and only against ``concept_id`` — never against free
    text."""
    return _clean(s).lower().replace("_", " ")


def _reasoning_sentence(name: str, r) -> str:
    """A definitional sentence for one KPI: its authored business meaning (+ authored impact).

    Both fields are authored, present-tense *definitions* of what the KPI measures and why it
    matters — never a statement that anything happened in the data. Empty authored fields are
    dropped, so nothing is fabricated."""
    meaning = _clean(getattr(r, "business_meaning", "")) if r is not None else ""
    impact = _clean(getattr(r, "business_impact", "")) if r is not None else ""
    if not meaning and not impact:
        return ""
    body = meaning.rstrip(".")
    if impact:
        body = f"{body}. {impact.rstrip('.')}" if body else impact.rstrip(".")
    return f"{name}: {body}."


# ── primary-metric resolution (three-pass, deterministic) ──────────────────────
def _concept_aliases(kpi, adapter) -> tuple[str, ...]:
    """v1.1 — the authored alias list for ``kpi``'s linked ontology concept (e.g. "sales" for the
    ``revenue`` concept). Same helper as ``business_plausibility.constraints._concept_aliases``
    (duplicated, not imported — see that module's docstring for why); closes the same gap: the
    column-level resolver already matches raw columns against a concept's aliases, but this
    lookup previously only checked the KPI's literal ``name``/``concept_id``."""
    domain_fn = getattr(adapter, "business_domain", None)
    domain = domain_fn() if callable(domain_fn) else None
    pack_key = domain.to_dict().get("lineage", {}).get("knowledgePack", "") if domain is not None else ""
    if "/" not in pack_key or not kpi.concept_id:
        return ()
    org, bu = pack_key.split("/", 1)
    try:
        from enterprise_knowledge import get_store
        pack = get_store().get(org, bu)
        concept = pack.concepts.get(kpi.concept_id) if pack else None
    except Exception:
        return ()
    return tuple(concept.aliases) if concept else ()


def _primary(metric: str, adapter):
    """The resolved KPI that matches the narrative's primary metric, with its reasoning.

    Three-pass lookup (in priority order — first match wins):

    1. **Name match (55A):** ``kpi.name`` case-insensitive exact equality. Fires for friendly
       metric names like ``"Customer Retention"``.
    2. **Concept match (55B):** ``_normalize(kpi.concept_id) == _normalize(metric)``. Fires when
       the metric is a raw column name such as ``"customer_retention_rate"`` whose authored KPI
       name (``"Customer Retention"``) would not match literally. Only KPIs flagged
       ``resolved_in_schema`` are tested (the ``resolved_kpis()`` default), keeping enrichment
       scoped to concepts actually present in the data.
    3. **Concept alias match (v1.1):** the metric name matches one of the linked concept's own
       authored aliases (e.g. "Sales" for the "revenue" concept's KPI "Net Revenue") — the same
       surface forms the column-level resolver already accepts one layer down.

    Returns ``None`` when no authored KPI matches — so a mismatched meaning can never be attached
    to the narrative."""
    m = _clean(metric).lower()
    if not m:
        return None
    m_norm = _normalize(metric)

    # Pass 1 — 55A: exact KPI name match (backward-compatible; highest priority)
    kpi = next((k for k in adapter.resolved_kpis() if _clean(k.name).lower() == m), None)

    # Pass 2 — 55B: normalised concept_id match (column-name style metrics)
    if kpi is None:
        kpi = next(
            (k for k in adapter.resolved_kpis()
             if k.concept_id and _normalize(k.concept_id) == m_norm),
            None,
        )

    # Pass 3 — v1.1: the metric matches one of the linked concept's own authored aliases.
    if kpi is None:
        kpi = next(
            (k for k in adapter.resolved_kpis()
             if m_norm in (_normalize(a) for a in _concept_aliases(k, adapter))),
            None,
        )

    if kpi is None:
        return None
    reasoning = next((r for r in adapter.executive_reasoning() if r.kpi_id == kpi.id), None)
    return kpi, reasoning


def resolves_to_authored_kpi(metric: str, adapter) -> bool:
    """True when ``metric`` would resolve to an authored KPI via the same two-pass lookup
    ``_primary()`` uses (name match, then concept_id match). Exposed for RC1's D-02 headline
    tie-break (``studio_session/orchestrator.py::_headline_from_ranking``), so headline selection
    and enrichment eligibility use one identical resolution rule instead of two that could drift."""
    if not _available(adapter):
        return False
    return _primary(metric, adapter) is not None


def build_enrichment(metric: str, adapter) -> dict | None:
    """Assemble the additive, fully-traced ``narrativeEnrichment`` block, scoped to the narrative's
    primary metric. Returns ``None`` when the adapter is unavailable or the primary metric is not
    authored (or authors nothing usable) — in which case the narrative stays byte-identical."""
    if not _available(adapter):
        return None
    pm = _primary(metric, adapter)
    if pm is None:
        return None
    kpi, reasoning = pm
    concept = kpi.concept_id

    meaning = _clean(getattr(reasoning, "business_meaning", "")) if reasoning is not None else ""
    impact = _clean(getattr(reasoning, "business_impact", "")) if reasoning is not None else ""
    sentence = _reasoning_sentence(kpi.name, reasoning)
    # Phase 65B: these authored fields were parsed all the way to the adapter (Phase 54A/54B) but
    # never surfaced in the enrichment block — dead data. Exposing them (additively; no existing
    # key changes) lets risk/recommendation enrichment build "cause → consequence" reasoning
    # (typical_causes) and driver "why it mattered" framing (leading/lagging indicators) from
    # authored text instead of describing only WHAT a KPI means.
    typical_causes = _clean(getattr(reasoning, "typical_causes", "")) if reasoning is not None else ""
    operational_meaning = _clean(getattr(reasoning, "operational_meaning", "")) if reasoning is not None else ""
    leading_indicators = list(getattr(reasoning, "leading_indicators", ()) or ()) if reasoning is not None else []
    lagging_indicators = list(getattr(reasoning, "lagging_indicators", ()) or ()) if reasoning is not None else []
    narrative_trigger = _clean(getattr(reasoning, "narrative_trigger", "")) if reasoning is not None else ""

    decisions = [d for d in adapter.executive_decisions()
                 if d.source_kpi == kpi.id and _clean(d.decision)][:_MAX_DECISIONS]
    rules = [r for r in adapter.business_rules()
             if r.concept_id == concept and _clean(r.message)][:_MAX_RULES]
    rels = [r for r in adapter.relationships()
            if concept in (r.from_concept, r.to_concept) and _clean(r.description)][:_MAX_RELS]

    # Nothing authored about this metric that we can use → no enrichment (byte-identical).
    if not (sentence or decisions or rules or rels):
        return None

    domain = adapter.business_domain()
    dom_lineage = domain.to_dict().get("lineage", {}) if domain else {}
    hints = adapter.narrative_hints()
    template_voicing = None
    if hints is not None:
        template_voicing = {
            "subjectSingular": hints.subject_singular, "subjectPlural": hints.subject_plural,
            "metricNoun": hints.metric_noun, "motifs": list(hints.motifs),
            "templates": {k: v for k, v in hints.templates},
        }

    return {
        "source": "narrative_enrichment",
        "applied": True,
        "domain": domain.domain if domain else None,
        "domainLabel": domain.label if domain else None,
        "knowledgePack": dom_lineage.get("knowledgePack", ""),
        "confidence": adapter.confidence(),
        "primaryMetric": {
            "kpiId": kpi.id, "name": kpi.name, "conceptId": concept, "direction": kpi.direction,
            "businessMeaning": meaning, "businessImpact": impact,
            "reasoningSentence": sentence, "lineage": kpi.lineage,
            "typicalCauses": typical_causes, "operationalMeaning": operational_meaning,
            "leadingIndicators": leading_indicators, "laggingIndicators": lagging_indicators,
            "narrativeTrigger": narrative_trigger,
        },
        "executiveDecisions": [{"decision": _clean(d.decision), "trigger": _clean(d.trigger),
                                "sourceKpi": d.source_kpi, "lineage": d.lineage} for d in decisions],
        "businessRules": [{"id": r.id, "severity": r.severity, "message": _clean(r.message),
                           "lineage": r.lineage} for r in rules],
        "relationships": [{"from": r.from_concept, "to": r.to_concept,
                           "description": _clean(r.description), "lineage": r.lineage} for r in rels],
        "templateVoicing": template_voicing,
        "enrichedFields": [],
    }


# ── the authored bullets appended to the reasoning (evidence stays first) ──────
def _rationale_bullets(block: dict) -> list[str]:
    """The authored, definitional bullets appended AFTER the evidence-derived rationale — the
    primary metric's meaning, its recommended decision(s), its data-quality rule(s) and its
    relationship(s). Each is a verbatim authored fragment behind a clear source marker, so it can
    never be mistaken for an evidence claim and is trivially traceable."""
    out: list[str] = []
    sentence = block.get("primaryMetric", {}).get("reasoningSentence", "")
    if sentence:
        out.append(_MEANING + sentence)
    for d in block.get("executiveDecisions", []):
        trig = f" (trigger: {d['trigger']})" if d.get("trigger") else ""
        out.append(f"{_DECISION}{d['decision']}{trig}")
    for r in block.get("businessRules", []):
        sev = f"[{r['severity']}] " if r.get("severity") else ""
        out.append(f"{_RULE}{sev}{r['message']}")
    for rel in block.get("relationships", []):
        out.append(f"{_REL}{rel['from']} → {rel['to']}: {rel['description']}")
    return out


def _append_clause(position: str, meaning: str) -> str:
    """Append one definitional clause to the position, preserving the evidence sentence verbatim as
    the prefix. Idempotent — never double-appends the same clause."""
    clause = f" In business terms, {meaning.rstrip('.')}."
    base = position.rstrip()
    if clause.strip() in base:
        return position
    return base + clause


def _meaning_and_cause(block: dict) -> str:
    """Phase 65B: business meaning + authored typical causes, combined into ONE clause — 'what it
    means' plus 'what usually drives it'. Both pieces are authored, present-tense DEFINITIONS
    (never a claim about the current dataset); the cause text is appended byte-for-byte so it
    stays verbatim-traceable to the authored corpus. Empty pieces are dropped — never fabricated."""
    pm = block.get("primaryMetric", {})
    meaning = _clean(pm.get("businessMeaning", ""))
    causes = _clean(pm.get("typicalCauses", ""))
    if not meaning:
        return ""
    if causes:
        return f"{meaning.rstrip('.')}. Typically driven by {causes.rstrip('.')}."
    return meaning


def _append_decision_clause(text: str, decision: str) -> str:
    """Phase 65B: append one authored executive-decision clause (idempotent) — gives risk
    mitigation / recommendation rationale a domain-specific action ("Scale the campaigns that
    clear the hurdle rate…") instead of only generic phrasing, using ONLY the authored
    ``executive_decision`` text verbatim."""
    clause = f" Recommended action — {decision.rstrip('.')}."
    base = text.rstrip()
    if clause.strip() in base:
        return text
    return base + clause


# ── the one public entry point ─────────────────────────────────────────────────
def enrich_narrative_authority(auth, adapter, *, metric: str | None = None):
    """Enrich a computed :class:`NarrativeAuthority`'s *wording* in place from authored semantics.

    ``metric`` is the narrative's primary metric name (the builder passes it); it gates the whole
    enrichment via the exact metric↔KPI-name match.

    No-op (returns ``auth`` untouched) when the adapter is unavailable or the primary metric is not
    authored → byte-identical. When it fires it (1) appends authored definitional bullets to
    ``rationale`` after the evidence bullets, (2) appends one definitional clause to
    ``executive_position``, and (3) attaches the additive ``narrative_enrichment`` block. It reads,
    but never writes, the archetype / headline / decision / confidence."""
    if not _available(adapter):
        return auth
    block = build_enrichment(metric or "", adapter)
    if block is None:
        return auth

    enriched_fields: list[str] = []

    bullets = _rationale_bullets(block)
    if bullets:
        auth.rationale = list(auth.rationale) + bullets      # evidence first, authored appended
        enriched_fields.append("rationale")

    meaning = block.get("primaryMetric", {}).get("businessMeaning", "")
    if meaning:
        auth.executive_position = _append_clause(auth.executive_position, meaning)
        enriched_fields.append("executivePosition")

    block["enrichedFields"] = enriched_fields
    auth.narrative_enrichment = block
    return auth


# ── Phase 55C — Decision Enrichment entry point ────────────────────────────────
def enrich_decision_package(pkg, adapter, *, metric: str | None = None):
    """Enrich a :class:`~decision_intelligence.models.DecisionPackage`'s *wording* in place from
    authored semantics (Phase 55C).

    ``metric`` is the decision's primary metric (``pkg.metric`` when omitted). It gates enrichment
    via the same two-pass ``_primary()`` lookup as 55A / 55B.

    **No-op** (``pkg`` untouched) when the adapter is unavailable or the primary metric is not
    authored → byte-identical to the pre-55C path.

    When enrichment fires it:

    1. Appends one authored definitional clause to ``pkg.recommended_option.rationale``
       (only for ``pkg.sufficient = True``; idempotent via :func:`_append_clause`).
    2. Attaches ``pkg.decision_enrichment`` — the additive, fully-traced authored-context block
       (same structure as ``narrativeEnrichment``).

    The recommended action, alternative action, scores, confidence, evidence ordering, and
    recommendation ordering are never changed."""
    if not _available(adapter):
        return pkg
    metric = _clean(metric or getattr(pkg, "metric", "") or "")
    block = build_enrichment(metric, adapter)
    if block is None:
        return pkg

    enriched_fields: list[str] = []

    # Append one definitional clause to the recommended option's rationale prose — only for
    # sufficient packages (insufficient rationale is an honesty guard, not enrichable).
    if getattr(pkg, "sufficient", False):
        opt = getattr(pkg, "recommended_option", None)
        if opt is not None:
            meaning = block.get("primaryMetric", {}).get("businessMeaning", "")
            if meaning:
                current = _clean(getattr(opt, "rationale", ""))
                enriched = _append_clause(current, meaning)
                if enriched != current:
                    opt.rationale = enriched
                    enriched_fields.append("recommendedOptionRationale")

    dec_block = dict(block)
    dec_block["source"] = "decision_enrichment"
    dec_block["enrichedFields"] = enriched_fields
    pkg.decision_enrichment = dec_block
    return pkg


# ── Phase 55D — StoryPlan Enrichment entry point ──────────────────────────────
def enrich_story_plan(plan, adapter, *, metric: str | None = None):
    """Enrich a :class:`~presentation_planner.models.StoryPlan` with scoped authored metadata
    (Phase 55D).

    ``metric`` is the story's primary metric (``plan.subject`` when omitted). Gates enrichment via
    the same two-pass ``_primary()`` lookup as 55A / 55B / 55C.

    No-op (returns ``plan`` unchanged) when the adapter is unavailable or the subject metric is not
    authored → byte-identical to the pre-55D path.

    Returns a **new** :class:`StoryPlan` (via :func:`dataclasses.replace`). StoryPlan is frozen —
    the original object is never mutated.

    Beat ordering, focal beats, archetypes, rhythm, beat wording and the SCQA arc are NEVER
    changed. ``enrichedFields`` is always empty — 55D is metadata-only enrichment attached
    *alongside* the governed plan, not a modification of it."""
    if not _available(adapter):
        return plan
    metric = _clean(metric or getattr(plan, "subject", "") or "")
    block = build_enrichment(metric, adapter)
    if block is None:
        return plan

    story_block = dict(block)
    story_block["source"] = "story_enrichment"
    # Business events: authored executive decisions that carry a sourceEvent (authored signals).
    story_block["businessEvents"] = [
        d for d in story_block.get("executiveDecisions", []) if d.get("sourceEvent")
    ]
    # Beat wording is never changed — enrichedFields is always empty for StoryPlan enrichment.
    story_block["enrichedFields"] = []

    return _dataclasses.replace(plan, story_enrichment=story_block)


# ── Phase 55E — Dashboard Enrichment entry point ─────────────────────────────
def enrich_dashboard_schema(schema: dict, adapter, *, metric: str | None = None) -> dict:
    """Enrich a dashboard schema dict with scoped authored metadata (Phase 55E).

    ``metric`` is the dashboard's primary (headline) metric. Gates enrichment via the same
    two-pass ``_primary()`` lookup as 55A / 55B / 55C / 55D.

    No-op (returns ``schema`` unchanged) when the adapter is unavailable or the primary
    metric is not authored → byte-identical to the pre-55E path.

    Mutates the schema dict in place (adds ``dashboardEnrichment`` key) and returns it.
    Widgets, layout, KPIs, charts, filters and quality scores are NEVER changed.
    ``enrichedFields`` is always empty — 55E is metadata-only enrichment."""
    if not _available(adapter):
        return schema
    metric = _clean(metric or "")
    block = build_enrichment(metric, adapter)
    if block is None:
        return schema

    dash_block = dict(block)
    dash_block["source"] = "dashboard_enrichment"
    # Business events: authored executive decisions that carry a sourceEvent (authored signals).
    dash_block["businessEvents"] = [
        d for d in dash_block.get("executiveDecisions", []) if d.get("sourceEvent")
    ]
    # Widget/layout/chart/filter wording is never changed — enrichedFields is always empty.
    dash_block["enrichedFields"] = []

    schema["dashboardEnrichment"] = dash_block
    return schema


# ── Phase 55F — Memo Enrichment entry point ──────────────────────────────────
def enrich_memo_schema(schema: dict, adapter, *, metric: str | None = None) -> dict:
    """Enrich an executive memo schema dict with scoped authored metadata (Phase 55F).

    ``metric`` is the memo's primary (lead) metric. Gates enrichment via the same
    two-pass ``_primary()`` lookup as 55A / 55B / 55C / 55D / 55E.

    No-op (returns ``schema`` unchanged) when the adapter is unavailable or the primary
    metric is not authored → byte-identical to the pre-55F path.

    Mutates the schema dict in place (adds ``memoEnrichment`` key) and returns it.
    Executive summary, highlights, recommendations, outlook, sections and metrics are
    NEVER changed. ``enrichedFields`` is always empty — 55F is metadata-only enrichment."""
    if not _available(adapter):
        return schema
    metric = _clean(metric or "")
    block = build_enrichment(metric, adapter)
    if block is None:
        return schema

    memo_block = dict(block)
    memo_block["source"] = "memo_enrichment"
    # Business events: authored executive decisions that carry a sourceEvent (authored signals).
    memo_block["businessEvents"] = [
        d for d in memo_block.get("executiveDecisions", []) if d.get("sourceEvent")
    ]
    # Memo content (summary, highlights, recommendations, outlook, sections) is never changed —
    # enrichedFields is always empty.
    memo_block["enrichedFields"] = []

    schema["memoEnrichment"] = memo_block
    return schema


# ── Phase 65A — Risk Enrichment entry point ──────────────────────────────────
def enrich_risk(risk, adapter, *, metric: str | None = None):
    """Enrich a :class:`~risk_engine.models.Risk`'s *wording* in place from authored semantics
    (Phase 65A). Mirrors :func:`enrich_decision_package`'s contract exactly, targeting the
    engine-agnostic risk model instead of the DecisionPackage.

    ``metric`` is the risk's own metric (``risk.metric`` when omitted). Gates enrichment via the
    same two-pass ``_primary()`` lookup as 55A-F.

    **No-op** (``risk`` untouched) when the adapter is unavailable or the metric is not authored
    → byte-identical to the pre-65A path.

    When it fires: appends one authored definitional clause (business meaning + typical causes,
    Phase 65B) to ``risk.impact`` (idempotent), appends one authored executive-decision clause to
    ``risk.mitigation`` when the pack authors one (idempotent, Phase 65B), and attaches
    ``risk.business_context`` — the additive, fully-traced authored-context block. Severity,
    confidence, score, type and evidence are never changed."""
    if not _available(adapter):
        return risk
    metric = _clean(metric or getattr(risk, "metric", "") or "")
    block = build_enrichment(metric, adapter)
    if block is None:
        return risk

    enriched_fields: list[str] = []
    meaning = _meaning_and_cause(block)
    if meaning:
        current = _clean(getattr(risk, "impact", ""))
        enriched = _append_clause(current, meaning)
        if enriched != current:
            risk.impact = enriched
            enriched_fields.append("impact")

    decisions = block.get("executiveDecisions", [])
    decision_text = _clean(decisions[0].get("decision", "")) if decisions else ""
    if decision_text:
        current_mit = _clean(getattr(risk, "mitigation", ""))
        enriched_mit = _append_decision_clause(current_mit, decision_text)
        if enriched_mit != current_mit:
            risk.mitigation = enriched_mit
            enriched_fields.append("mitigation")

    risk_block = dict(block)
    risk_block["source"] = "risk_enrichment"
    risk_block["enrichedFields"] = enriched_fields
    risk.business_context = risk_block
    return risk


# ── Phase 65A — Recommendation Enrichment entry point ────────────────────────
def enrich_recommendation(rec, adapter, *, metric: str | None = None):
    """Enrich a :class:`~recommendation_engine.models.Recommendation`'s *wording* in place from
    authored semantics (Phase 65A). Mirrors :func:`enrich_risk` exactly, targeting
    ``rec.rationale`` instead of ``impact``.

    **No-op** (``rec`` untouched) when the adapter is unavailable or the metric is not authored
    → byte-identical to the pre-65A path. Action, type, urgency, impact/confidence/score and
    supporting-evidence lists are never changed — domain-specific action vocabulary (Phase 65B)
    is added to ``rationale`` as an authored "Recommended action —" clause, never by rewriting
    ``action`` itself, so the engine's own evidence-derived directive is never second-guessed."""
    if not _available(adapter):
        return rec
    metric = _clean(metric or getattr(rec, "metric", "") or "")
    block = build_enrichment(metric, adapter)
    if block is None:
        return rec

    enriched_fields: list[str] = []
    meaning = _meaning_and_cause(block)
    if meaning:
        current = _clean(getattr(rec, "rationale", ""))
        enriched = _append_clause(current, meaning)
        if enriched != current:
            rec.rationale = enriched
            enriched_fields.append("rationale")

    decisions = block.get("executiveDecisions", [])
    decision_text = _clean(decisions[0].get("decision", "")) if decisions else ""
    if decision_text:
        current_rat = _clean(getattr(rec, "rationale", ""))
        enriched_rat = _append_decision_clause(current_rat, decision_text)
        if enriched_rat != current_rat:
            rec.rationale = enriched_rat
            if "rationale" not in enriched_fields:
                enriched_fields.append("rationale")

    rec_block = dict(block)
    rec_block["source"] = "recommendation_enrichment"
    rec_block["enrichedFields"] = enriched_fields
    rec.business_context = rec_block
    return rec


# ── Phase 65B — Executive Briefing Enrichment entry point ────────────────────
def enrich_briefing(briefing, adapter, *, metric: str | None = None):
    """Enrich an :class:`~analysis_planner.models.ExecutiveBriefing`'s *wording* in place from
    authored semantics (Phase 65B — FIX 6, closing the last surface Decision Intelligence's
    pattern hadn't reached: the Phase 27 autonomous-mode "senior analyst" briefing).

    ``metric`` is the briefing's lead metric (the caller passes the top prioritized insight's
    metric — ``ExecutiveBriefing`` has no single metric field of its own). Gates enrichment via
    the same two-pass ``_primary()`` lookup as every other 55/65-series consumer.

    **No-op** (``briefing`` untouched) when the adapter is unavailable or the metric is not
    authored → byte-identical to the pre-65B path.

    When it fires: appends one authored meaning+cause clause to ``briefing.situation``
    (idempotent) and attaches ``briefing.business_context``. ``headline``, ``complication``,
    ``outlook`` and ``priorities`` — the SCQA structure Phase 27 already computed from ranked
    insights/recommendations — are never changed."""
    if not _available(adapter):
        return briefing
    metric = _clean(metric or "")
    block = build_enrichment(metric, adapter)
    if block is None:
        return briefing

    enriched_fields: list[str] = []
    meaning = _meaning_and_cause(block)
    if meaning:
        current = _clean(getattr(briefing, "situation", ""))
        enriched = _append_clause(current, meaning)
        if enriched != current:
            briefing.situation = enriched
            enriched_fields.append("situation")

    briefing_block = dict(block)
    briefing_block["source"] = "briefing_enrichment"
    briefing_block["enrichedFields"] = enriched_fields
    briefing.business_context = briefing_block
    return briefing


# ── benchmark helpers (deterministic; used by tests and the phase report) ──────
def _authored_corpus(adapter) -> str:
    """Every authored string the adapter can surface — the ground truth an enriched narrative must
    stay within. Used to prove the unsupported-statement count is zero.

    Phase 65B: includes ``typical_causes`` now that Risk/Recommendation enrichment appends it —
    it was authored content all along, just not previously part of anything the platform
    appended, so it had never needed to be in this ground-truth set."""
    if not _available(adapter):
        return ""
    parts: list[str] = []
    for r in adapter.executive_reasoning():
        parts += [_clean(getattr(r, "business_meaning", "")), _clean(getattr(r, "business_impact", "")),
                  _clean(getattr(r, "typical_causes", ""))]
    for r in adapter.business_rules():
        parts.append(_clean(r.message))
    for rel in adapter.relationships():
        parts.append(_clean(rel.description))
    for d in adapter.executive_decisions():
        parts += [_clean(d.decision), _clean(d.trigger)]
    return " \n ".join(p for p in parts if p)


def unsupported_statement_count(added_bullets: list[str], adapter) -> int:
    """How many appended bullets contain text NOT verbatim-traceable to an authored string. By
    construction this is always 0 — every bullet is authored content wrapped in fixed markers and
    scaffolds. We strip the markers/scaffolds *we* added (marker prefix, ``[severity]`` tag, the
    ``<name>:`` / ``<from> → <to>:`` lead-in and the ``(trigger: …)`` suffix) and require **every**
    remaining sentence fragment to be a substring of the authored corpus."""
    corpus = _authored_corpus(adapter)
    count = 0
    for b in added_bullets:
        core = b
        for pref in (_MEANING, _DECISION, _RULE, _REL):
            if core.startswith(pref):
                core = core[len(pref):]
                break
        core = core.split(" (trigger:", 1)[0]          # decision trigger suffix we added
        if core.startswith("["):                       # rule severity tag we added
            core = core.split("] ", 1)[-1]
        if ": " in core:                               # "<name>:" or "<from> → <to>:" scaffold
            core = core.split(": ", 1)[-1]
        pieces = [p.strip().rstrip(".") for p in core.split(". ") if p.strip()]
        if not pieces or not all(p in corpus for p in pieces):
            count += 1
    return count


def enrichment_metrics(before: dict, after: dict, adapter, added_bullets: list[str]) -> dict:
    """Deterministic before/after metrics for the phase report."""
    def _text(d: dict) -> str:
        return str(d.get("executivePosition", "")) + " " + " ".join(d.get("rationale", []))

    before_txt, after_txt = _text(before), _text(after)

    def _markers(t: str) -> int:
        return sum(t.count(p) for p in (_MEANING, _DECISION, _RULE, _REL))

    return {
        "businessTermMarkersBefore": _markers(before_txt),
        "businessTermMarkersAfter": _markers(after_txt),
        "rationaleBulletsBefore": len(before.get("rationale", [])),
        "rationaleBulletsAfter": len(after.get("rationale", [])),
        "charsBefore": len(before_txt),
        "charsAfter": len(after_txt),
        "unsupportedStatements": unsupported_statement_count(added_bullets, adapter),
        "enrichedFields": (after.get("narrativeEnrichment", {}) or {}).get("enrichedFields", []),
    }
