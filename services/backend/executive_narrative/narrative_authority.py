"""
Phase 36.1 / 36.2 / 36.5 / 36.6 / 36.7 — Narrative Authority.

ONE business → ONE narrative → ONE archetype → ONE headline → ONE decision, computed once
per package and consumed by every surface. No surface selects its own archetype anymore.

This is narrative GOVERNANCE: it consumes existing intelligence (the Phase 35 EntityRootCause
is the primary driver, plus optional InsightGraph/decision hints) and decides the canonical
story. It runs no analytics of its own.

Stasis governance (36.6) is authoritative: a business that has been flat for years CANNOT be
narrated as a turnaround or a risk alert, regardless of what a legacy archetype path said.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# 36.2 — the allowed archetypes (exactly one per package)
GROWTH_ACCELERATION = "growth_acceleration"
GROWTH_CONCENTRATION = "growth_concentration"
STRATEGIC_STAGNATION = "strategic_stagnation"
MIXED_PICTURE = "mixed_picture"
CONTROLLED_DECLINE = "controlled_decline"
TURNAROUND_REQUIRED = "turnaround_required"
STRUCTURAL_RISK = "structural_risk"

_ALLOWED = {
    GROWTH_ACCELERATION, GROWTH_CONCENTRATION, STRATEGIC_STAGNATION, MIXED_PICTURE,
    CONTROLLED_DECLINE, TURNAROUND_REQUIRED, STRUCTURAL_RISK,
}

# 36.7 — meaningful headlines (never "Revenue Analysis" / "Risk Summary")
_HEADLINES = {
    STRATEGIC_STAGNATION: "The Business Is Standing Still",
    GROWTH_ACCELERATION: "Growth Is Accelerating",
    GROWTH_CONCENTRATION: "Performance Remains Concentrated",
    MIXED_PICTURE: "A Mixed Picture With No Single Driver",
    CONTROLLED_DECLINE: "Current Trajectory Suggests Gradual Erosion",
    TURNAROUND_REQUIRED: "A Turnaround Is Required",
    STRUCTURAL_RISK: "Structural Risk Is Building",
}

# new taxonomy → legacy archetype id, so existing renderers/exports keep working
_LEGACY = {
    STRATEGIC_STAGNATION: "steady_state",
    GROWTH_ACCELERATION: "growth_story",
    GROWTH_CONCENTRATION: "opportunity",
    # A mixed picture with no single driver and a "hold" decision is a NEUTRAL story, not a
    # turnaround (which implies decline→recovery). Mapping it to "turnaround" stamped the
    # contradictory "turnaround" label + alarmist pacing onto a stable business.
    MIXED_PICTURE: "steady_state",
    CONTROLLED_DECLINE: "risk_alert",
    TURNAROUND_REQUIRED: "turnaround",
    STRUCTURAL_RISK: "risk_alert",
}

# archetypes a high-confidence stasis verdict forbids (36.6)
_STASIS_FORBIDS = {TURNAROUND_REQUIRED, STRUCTURAL_RISK, CONTROLLED_DECLINE, GROWTH_ACCELERATION}
_STASIS_CONF_THRESHOLD = 0.55


@dataclass
class CanonicalDecision:
    """The one decision every surface references (36.5)."""
    option_a: str
    option_b: str
    chosen: str               # "A" | "B"
    reason: str
    supporting: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"optionA": self.option_a, "optionB": self.option_b, "chosen": self.chosen,
                "reason": self.reason, "supporting": self.supporting}


@dataclass
class NarrativeAuthority:
    """The single canonical narrative for a package."""
    archetype: str            # one of _ALLOWED (new taxonomy)
    headline: str             # the one headline every surface shows
    executive_position: str
    root_cause_summary: str
    decision: CanonicalDecision
    confidence: float
    rationale: list[str] = field(default_factory=list)
    # 54C: OPTIONAL, additive business-context traceability sourced ONLY from the Narrative Adapter
    # (Phase 54B). None on the default/disabled path — and then OMITTED from to_dict(), so the
    # governed narrative and every stamped surface remain byte-identical. It never influences the
    # archetype, headline, decision, confidence or any wording; it is read-only lineage only.
    business_context: dict | None = None
    # 55A: OPTIONAL, additive narrative-enrichment prose block (authored, definitional business
    # semantics) produced by narrative_enrichment.enrich_narrative_authority. None on the
    # default/disabled path → OMITTED from to_dict() → byte-identical. When present it accompanies
    # (never overwrites) the enriched wording; it never touches the archetype, headline, decision
    # choice, confidence, numbers or ordering.
    narrative_enrichment: dict | None = None

    @property
    def legacy_archetype(self) -> str:
        return _LEGACY.get(self.archetype, "steady_state")

    def to_dict(self) -> dict:
        out = {
            "archetype": self.archetype,
            "legacyArchetype": self.legacy_archetype,
            "headline": self.headline,
            "executivePosition": self.executive_position,
            "rootCauseSummary": self.root_cause_summary,
            "decision": self.decision.to_dict(),
            "confidence": round(self.confidence, 2),
            "rationale": self.rationale,
        }
        # Additive only when the adapter supplied context (feature-flag ON). Absent by default →
        # byte-identical output.
        if self.business_context is not None:
            out["businessContext"] = self.business_context
        # 55A: additive authored-wording enrichment (also absent by default → byte-identical).
        if self.narrative_enrichment is not None:
            out["narrativeEnrichment"] = self.narrative_enrichment
        return out


# ── builder ───────────────────────────────────────────────────────────────────────

def _archetype_from_rc(rc, *, hint: str | None) -> tuple[str, list[str]]:
    """Map the entity root-cause verdict (+ optional legacy hint) to one archetype."""
    from entity_intelligence import primary_case
    rationale: list[str] = []
    case = primary_case(rc)

    # 36.6 stasis governance — authoritative
    stasis = getattr(rc, "stasis", None)
    if stasis is not None and getattr(stasis, "is_stasis", False) \
            and getattr(stasis, "confidence", 0) >= _STASIS_CONF_THRESHOLD:
        rationale.append(
            f"Stasis confidence {stasis.confidence:.2f} ≥ {_STASIS_CONF_THRESHOLD}: a flat "
            f"business cannot be a turnaround/risk story. Archetype forced to strategic_stagnation.")
        if hint in _STASIS_FORBIDS:
            rationale.append(f"Overrode legacy hint '{hint}' (forbidden under stasis).")
        return STRATEGIC_STAGNATION, rationale

    if case == "concentrated":
        # direction of the lead movement decides growth vs decline concentration
        lead = rc.chain.causes[0] if (rc.chain and rc.chain.causes) else None
        declining = lead is not None and "fell" in (lead.behavior or "").lower()
        arche = CONTROLLED_DECLINE if declining else GROWTH_CONCENTRATION
        rationale.append(f"Concentrated movement → {arche} (lead {'decline' if declining else 'gain'}).")
        return arche, rationale
    if case in ("diffuse", "offsetting"):
        rationale.append(f"{case} attribution → mixed_picture (no single driver).")
        return MIXED_PICTURE, rationale
    # below_noise without a stasis finding = broadly stable but thin history
    rationale.append("Movement below noise → strategic_stagnation (broadly unchanged).")
    return STRATEGIC_STAGNATION, rationale


def _business_context_from_adapter(adapter) -> dict | None:
    """Assemble additive, read-only business-context traceability using ONLY the Narrative
    Adapter's public interfaces (Phase 54B) — pack, concept, KPI, reasoning, rules, relationships,
    decisions, confidence and lineage.

    Returns ``None`` when the adapter is absent, disabled or unavailable (feature-flag OFF), so the
    narrative is byte-identical to the pre-wiring path. Narrative Authority consumes the adapter's
    public interfaces only (duck-typed — no hard EKL import); it never touches the context object's
    internals, generates no reasoning, injects no template, applies no heuristic and calls no LLM."""
    if adapter is None or not getattr(adapter, "is_available", False):
        return None
    domain = adapter.business_domain()
    hints = adapter.narrative_hints()
    expl = adapter.explainability()
    return {
        "source": "narrative_adapter",
        "domain": domain.to_dict() if domain else None,
        "resolvedKpis": [k.to_dict() for k in adapter.resolved_kpis()],
        "executiveReasoning": [r.to_dict() for r in adapter.executive_reasoning()],
        "businessRules": [r.to_dict() for r in adapter.business_rules()],
        "relationships": [r.to_dict() for r in adapter.relationships()],
        "executiveDecisions": [d.to_dict() for d in adapter.executive_decisions()],
        "narrativeHints": hints.to_dict() if hints else None,
        "explainability": expl.to_dict() if expl else None,
        "confidence": adapter.confidence(),
    }


def build_narrative_authority(rc, *, legacy_hint: str | None = None,
                              decision=None, adapter=None) -> NarrativeAuthority:
    """Compute the canonical narrative from the EntityRootCause (+ optional hints).

    ``adapter`` — an optional Phase 54B Narrative Adapter (feature-flagged; default ``None``). When
    supplied and available, its authored business context is attached as read-only traceability; it
    does NOT change the archetype, headline, decision, confidence or any wording. When omitted or
    disabled the result is byte-identical to the pre-54C narrative."""
    from entity_intelligence import executive_position, primary_case

    archetype, rationale = _archetype_from_rc(rc, hint=legacy_hint)
    metric = getattr(rc, "metric", "Revenue")
    headline = _HEADLINES[archetype]

    # growth_concentration headline names the entity when we have it
    if archetype == GROWTH_CONCENTRATION and rc.chain and rc.chain.causes:
        headline = f"Performance Remains Concentrated in {rc.chain.causes[0].entity}"

    position = executive_position(rc, metric)
    root_cause_summary = getattr(rc, "headline", "") or position

    # 36.5 canonical decision — prefer an existing strategic decision, else derive from rc
    canon = _decision_from(rc, decision, archetype, adapter=adapter, metric=metric)

    conf = 0.6
    stasis = getattr(rc, "stasis", None)
    if stasis is not None and getattr(stasis, "is_stasis", False):
        conf = max(conf, stasis.confidence)
    elif rc.chain is not None:
        conf = max(conf, rc.chain.confidence)

    auth = NarrativeAuthority(
        archetype=archetype, headline=headline, executive_position=position,
        root_cause_summary=root_cause_summary, decision=canon, confidence=conf,
        rationale=rationale)
    # 54C wiring: attach adapter-sourced business context (additive; None → byte-identical).
    auth.business_context = _business_context_from_adapter(adapter)
    # 55A enrichment: enrich the narrative WORDING from authored semantics (additive & definitional;
    # verdict/numbers/ordering untouched). No-op when the adapter is unavailable → byte-identical.
    # Runs after the canonical narrative is fully computed, so it can only read the verdict.
    if adapter is not None and getattr(adapter, "is_available", False):
        from narrative_enrichment import enrich_narrative_authority
        enrich_narrative_authority(auth, adapter, metric=metric)
    return auth


def _decision_from(rc, decision, archetype, *, adapter=None, metric=None) -> CanonicalDecision:
    # supporting entities: largest current base + best opportunity
    support: list[str] = []
    try:
        from entity_intelligence.surface_adapter import _largest_base
        base = _largest_base(rc)
        if base:
            support.append(f"largest base {base[1]}")
    except Exception:
        pass
    if getattr(rc, "opportunities", None):
        support.append(f"emerging {rc.opportunities[0].entity}")

    if archetype == STRATEGIC_STAGNATION:
        # v1.2 Task 2/7 — domain-aware phrasing. "Build a new growth engine" is SaaS/startup
        # jargon fired unconditionally for every domain (found live on an HR dataset). Pick
        # language from the detected domain instead; never touches the decision itself (still A).
        from .domain_language import domain_from_adapter, stagnation_initiative
        domain = domain_from_adapter(adapter)
        option_a = stagnation_initiative(domain, metric or getattr(rc, "metric", None))
        return CanonicalDecision(
            option_a=option_a,
            option_b="Continue optimising the existing base",
            chosen="A",
            reason="No organic growth signal exists in the current portfolio.",
            supporting=support)
    if archetype in (CONTROLLED_DECLINE, STRUCTURAL_RISK, TURNAROUND_REQUIRED):
        return CanonicalDecision(
            option_a="Act on the identified deterioration now",
            option_b="Hold and monitor for confirmation",
            chosen="A", reason="A concentrated negative signal is present.", supporting=support)
    if archetype in (GROWTH_CONCENTRATION, GROWTH_ACCELERATION):
        return CanonicalDecision(
            option_a="Double-fund the proven growth segment",
            option_b="Diversify to reduce concentration risk",
            chosen="A", reason="A genuine, concentrated growth signal is present.", supporting=support)
    return CanonicalDecision(
        option_a="Investigate before committing capital",
        option_b="Hold current allocation",
        chosen="B", reason="No single driver dominates; evidence is mixed.", supporting=support)


def is_allowed(archetype: str) -> bool:
    return archetype in _ALLOWED
