"""
v1.2 Task 1 — Executive Narrative Refinement: a deterministic evidence validator.

The narrative layer (Phase 36/43) is sacrosanct on VERDICT — this module never touches
archetype, direction, confidence or numbers. It gates one thing: whether the WORDING is
allowed to assert a holistic business-capability judgement (capability, productivity,
leadership, customer loyalty, market leadership, operational excellence, maturity) that no
authored KPI actually measures.

Concretely found live (v1.2 audit): the ``hr`` pack's own ``narratives.json`` authors
``metric_noun: "workforce health and capability"`` — the domain vocabulary Phase 43E grounds
into EVERY archetype's headline, including ``strategic_stagnation``/``mixed_picture``, the two
archetypes the taxonomy itself defines as "no reliable single driver" (Phase 36.2/36.6). The
live HR memo read: "Payroll Cost moved within recent ranges; no statistically reliable root
cause explains the change" directly beneath a headline claiming "Workforce Health And
Capability Has Plateaued" — the exact BAD pattern the v1.2 brief's own worked example names.

``validate()`` is deterministic and reusable: called from the grounding layer
(``semantic_enrichment.narrative_ground``) and from ``qa_engine``'s new
``check_business_language``/``check_executive_evidence_chain`` (Task 9) so the same rule
governs both generation and QA.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# The mission's own forbidden list, verbatim (never infer these unless a KPI concept backs them).
INFERENTIAL_TERMS: tuple[str, ...] = (
    "capability", "productivity", "leadership", "customer loyalty",
    "market leadership", "operational excellence", "maturity",
)

# Archetypes the taxonomy itself already defines as "no reliable single driver" (36.2/36.6) —
# the only cases where an inferential noun could be standing in for evidence that doesn't
# exist. growth_acceleration/growth_concentration/controlled_decline/turnaround_required/
# structural_risk are all backed by a concentrated, evidenced entity-level driver — gating
# those too would contradict verdicts the reasoning engine already earned the right to state.
LOW_EVIDENCE_ARCHETYPES: frozenset[str] = frozenset({"strategic_stagnation", "mixed_picture"})


@dataclass
class EvidenceVerdict:
    """Result of validating one piece of narrative wording."""
    flagged_term: str | None = None
    downgraded: bool = False
    reasons: list[str] = field(default_factory=list)

    @property
    def clean(self) -> bool:
        return self.flagged_term is None


def find_inferential_term(text: str) -> str | None:
    """The first forbidden term literally present in ``text``, or ``None``."""
    low = (text or "").lower()
    for term in INFERENTIAL_TERMS:
        if term in low:
            return term
    return None


def needs_downgrade(archetype: str | None, text: str) -> EvidenceVerdict:
    """Does ``text`` assert an inferential business judgement the current archetype's evidence
    doesn't support? Only low-evidence archetypes are gated — a concentrated, evidenced verdict
    (growth/decline) is allowed to use strong language because the reasoning engine already
    named a real driver for it."""
    term = find_inferential_term(text)
    if term is None:
        return EvidenceVerdict()
    if (archetype or "") not in LOW_EVIDENCE_ARCHETYPES:
        return EvidenceVerdict(flagged_term=term, downgraded=False,
                                reasons=[f"'{term}' present but archetype '{archetype}' has a "
                                         f"concentrated evidenced driver — not gated"])
    return EvidenceVerdict(flagged_term=term, downgraded=True, reasons=[
        f"'{term}' is an inferential business-capability claim; archetype '{archetype}' has "
        f"no reliable single driver (Phase 36.2/36.6) to support it"])


def evidence_safe_clause(metric: str, direction_phrase: str, flagged_term: str) -> str:
    """The v1.2 brief's own GOOD-example shape: state the measured fact, then say plainly that
    the inferential claim cannot be established from current data."""
    metric = metric or "The tracked metric"
    return (f"{metric} {direction_phrase}. Evidence supports a shift in {metric}; current data "
            f"cannot determine whether this reflects {flagged_term} — that would require "
            f"additional driver-level evidence.")
