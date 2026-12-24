"""
Phase 48C — additive Enterprise Knowledge Layer integration.

``consult_knowledge(model, profile)`` runs AFTER the legacy enrichment has produced its
:class:`DomainProfile`, and *additively* improves it using the deterministic Enterprise
Knowledge Layer — without ever overriding a confident legacy decision:

  • Column level: a legacy annotation is upgraded **only when legacy left it OTHER** (genuinely
    unclassified). A column the legacy annotator already understood is never touched, so every
    known/golden dataset produces an identical profile.
  • Domain level: the EKL's domain is adopted **only when legacy fell to generic / unconfident**.
    When both are confident and disagree, the legacy (authoritative) call is kept and the
    disagreement is recorded in ``signals`` — deterministic, logged, never silent.

It is fully fail-safe: disabled via ``EKL_INTEGRATION=off``, and any error (including the EKL
being unavailable) returns the legacy profile unchanged. Traceability for every upgraded concept
is written into the annotation's ``evidence`` (source pack, matched alias/method, confidence).
"""

from __future__ import annotations

import logging
import os

from semantic_model.models import SemanticModel

from .models import KPI_CONCEPTS, ConceptRole, DomainProfile

_log = logging.getLogger(__name__)


def _enabled() -> bool:
    return os.environ.get("EKL_INTEGRATION", "on").strip().lower() not in ("off", "0", "false", "no")


def _schema_inputs(profile: DomainProfile):
    cols = [(a.column, a.field_kind, a.table) for a in profile.annotations]
    tables = sorted({a.table for a in profile.annotations
                     if a.table and not a.table.startswith("(")})
    return cols, tables


def consult_knowledge(model: SemanticModel, profile: DomainProfile) -> DomainProfile:
    """Additively enrich ``profile`` with EKL knowledge. Returns the (same) profile object.

    Never raises into the caller and never changes a confident legacy decision."""
    if not _enabled():
        return profile
    try:
        import enterprise_knowledge as ek  # lazy: no import-time coupling/cycle
    except Exception:
        return profile

    try:
        cols, tables = _schema_inputs(profile)
        if not cols:
            return profile
        schema = ek.SchemaInput(
            columns=[ek.SchemaColumn(name=c, role=r, table=t) for c, r, t in cols],
            tables=tables, org="generic")
        kp = ek.resolve(schema)
    except Exception as e:  # the EKL must never break enrichment
        _log.debug("EKL consult skipped (%s)", e)
        return profile
    if kp is None:
        return profile

    by_col = {m.column: m for m in kp.mappings}

    # ── column-level: fill ONLY what legacy left OTHER ───────────────────────────
    upgrades = 0
    for ann in profile.annotations:
        if ann.concept is not ConceptRole.OTHER:
            continue  # never second-guess a legacy classification
        m = by_col.get(ann.column)
        if not m or not m.resolved or not ek.is_valid_role(m.concept_role):
            continue
        prior = ann.evidence
        ann.concept = ConceptRole(m.concept_role)
        ann.confidence = round(max(ann.confidence, m.confidence), 2)
        ann.evidence = (f"ekl:{kp.org}/{kp.business_unit} {m.method} "
                        f"'{m.matched}' conf={m.confidence:.2f} (legacy: {prior})")
        upgrades += 1

    # ── domain-level: adopt EKL only when legacy is NOT confident ────────────────
    if not profile.is_confident and kp.is_confident:
        pack = ek.get_store().get(kp.org, kp.business_unit)
        nar = pack.narratives if pack else {}
        profile.signals.append(
            f"ekl domain '{kp.domain}' ({kp.confidence:.2f}) adopted "
            f"(legacy was '{profile.domain}'/{profile.confidence:.2f})")
        profile.domain = kp.domain
        profile.label = kp.label
        profile.confidence = round(kp.confidence, 2)
        kc: list[str] = []
        for m in kp.resolved_mappings():
            if ek.is_valid_role(m.concept_role) and ConceptRole(m.concept_role) in KPI_CONCEPTS \
                    and m.concept_role not in kc:
                kc.append(m.concept_role)
        if kc:
            profile.kpi_concepts = kc
        if nar:
            profile.actor_terms = list(nar.get("actor_terms", profile.actor_terms))
            profile.subject_singular = nar.get("subject_singular", profile.subject_singular)
            profile.subject_plural = nar.get("subject_plural", profile.subject_plural)
            profile.metric_noun = nar.get("metric_noun", profile.metric_noun)
    elif profile.is_confident and kp.is_confident and kp.domain != profile.domain:
        # Disagreement: the legacy (authoritative) call is KEPT. We log it for explainability
        # (deterministic, not silent) but deliberately do NOT touch the profile — so a confident
        # known-domain enrichment stays byte-identical whether the EKL is on or off.
        _log.info("EKL disagreement on %s: legacy=%s(%.2f) ekl=%s(%.2f) — kept legacy",
                  getattr(model, "name", "?"), profile.domain, profile.confidence,
                  kp.domain, kp.confidence)

    if upgrades:
        profile.signals.append(f"ekl: upgraded {upgrades} unclassified column(s)")
        _log.debug("EKL upgraded %d OTHER column(s) on %s", upgrades, getattr(model, "name", "?"))
    return profile
