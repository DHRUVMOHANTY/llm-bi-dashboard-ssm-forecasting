"""
Phase 43E — domain narrative grounding.

The narrative authority (Phase 36) decides the *verdict* — stagnation, growth, decline.
That verdict is sacrosanct (stasis governance, polarity guards) and is NOT touched here.
What this layer changes is the **vocabulary**: it re-phrases the canonical headline and
executive position in the detected domain's language, so a flat racing league reads
"Championship Performance Has Plateaued" (naming drivers/constructors/races) instead of
the generic "The Business Is Standing Still".

Grounding only fires for a confident domain; otherwise the generic narrative stands. It
never alters direction/archetype — only the noun the verdict is spoken about.
"""

from __future__ import annotations

# Archetype (new taxonomy) → headline template keyed on the domain metric noun.
# Templates avoid verb-agreement traps ("Has Plateaued" works for GMV, Sales, Points alike).
_TEMPLATES = {
    "strategic_stagnation": "{metric} Has Plateaued",
    "growth_acceleration": "{metric} Is Accelerating",
    "growth_concentration": "{metric} Is Concentrated",
    "mixed_picture": "A Mixed Picture Across {subject}",
    "controlled_decline": "{metric} Is Gradually Eroding",
    "turnaround_required": "{metric} Needs a Turnaround",
    "structural_risk": "Structural Risk Is Building in {subject}",
}

# Direction word for the grounding clause (keeps the verdict's polarity explicit).
_DIRECTION = {
    "strategic_stagnation": "has held broadly flat",
    "growth_acceleration": "is accelerating",
    "growth_concentration": "is increasingly concentrated",
    "mixed_picture": "shows no single direction",
    "controlled_decline": "is gradually eroding",
    "turnaround_required": "requires a turnaround",
    "structural_risk": "is exposed to building structural risk",
}


def _titleize(noun: str) -> str:
    """Title-case a metric noun while preserving acronyms (GMV, ARR, MRR)."""
    return " ".join(w if (w.isupper() and len(w) <= 4) else w.capitalize()
                    for w in noun.split())


def _actor_clause(actors: list[str]) -> str:
    actors = [a for a in actors if a][:3]
    if not actors:
        return ""
    if len(actors) == 1:
        return actors[0]
    return ", ".join(actors[:-1]) + " and " + actors[-1]


def ground_narrative(authority, enrichment: dict | None, *, metric: str | None = None) -> dict:
    """Re-phrase ``authority`` (a NarrativeAuthority) in domain language, in place.

    Returns a small report dict; mutates ``authority.headline`` /
    ``authority.executive_position`` only when a confident domain is available and a
    template exists for the archetype. No-op (and reported as such) otherwise.

    ``metric`` (v1.2 Task 1, optional) — the literal metric name driving the verdict. When the
    authored domain vocabulary's ``metricNoun`` asserts an inferential business-capability claim
    (capability/productivity/leadership/…) on an archetype with no reliable single driver, the
    grounding falls back to this literal metric name instead — see ``evidence_language``.
    """
    report = {"grounded": False, "domain": None, "before": getattr(authority, "headline", None)}
    if not enrichment or not enrichment.get("isConfident"):
        return report
    archetype = getattr(authority, "archetype", None)
    template = _TEMPLATES.get(archetype)
    if not template:
        return report

    from executive_narrative.evidence_language import needs_downgrade
    raw_metric_noun = enrichment.get("metricNoun") or "performance"
    verdict = needs_downgrade(archetype, raw_metric_noun)
    subject = enrichment.get("subjectPlural") or "the business"
    actors = enrichment.get("actorTerms") or []
    direction = _DIRECTION.get(archetype, "is steady")

    # v1.2 Task 2/7 — the EKL Narrative Adapter (gated by EKL_NARRATIVE_ADAPTER, off by default)
    # may not have resolved a domain even when THIS module's own domain signal (always-on by
    # default — semantic_enrichment/knowledge_bridge.py) did. Re-derive the stagnation decision's
    # phrasing from this domain too, so "Build a new growth engine" never survives on a confidently
    # detected domain merely because the separate adapter flag happens to be off.
    if archetype == "strategic_stagnation" and enrichment.get("domain"):
        decision = getattr(authority, "decision", None)
        if decision is not None and getattr(decision, "option_a", None):
            from executive_narrative.domain_language import stagnation_initiative
            decision.option_a = stagnation_initiative(enrichment.get("domain"), metric or raw_metric_noun)

    if verdict.downgraded:
        # v1.2 Task 1: don't ground an unevidenced capability/leadership/productivity claim —
        # fall back to the literal metric name, and say plainly what the data can't establish.
        literal = _titleize(metric or raw_metric_noun)
        new_headline = template.format(metric=literal, subject=subject)
        prior_pos = (getattr(authority, "executive_position", "") or "").strip()
        caveat = (f"Evidence supports a change in {literal}; current data cannot determine "
                  f"whether this reflects {verdict.flagged_term} — that would require "
                  f"additional driver-level evidence.")
        grounded_pos = f"{literal} {direction} over the period. {caveat}" \
            + ((" " + prior_pos) if prior_pos else "")
        authority.headline = new_headline
        authority.executive_position = grounded_pos
        report.update({"grounded": True, "domain": enrichment.get("domain"), "after": new_headline,
                        "evidenceDowngraded": True, "downgradedTerm": verdict.flagged_term})
        return report

    # Executive Quality Sprint 1 — the archetype template must interpolate the ACTUAL headline
    # KPI the ranking selected (``metric``), not the domain's generic vocabulary noun. Before this
    # fix, every dashboard in a detected domain got the SAME phrase regardless of which metric was
    # actually driving the story (e.g. "Sales Has Plateaued" fired on HR/Finance/Marketing dashboards
    # alike, because ``raw_metric_noun`` is a static per-domain constant in domains.py, unrelated to
    # the specific metric this run selected) — Phase 71's own top finding (F020, 51/76 dashboards).
    # The domain noun is now only a fallback for when no concrete metric name is available.
    metric_noun = _titleize(metric) if metric else _titleize(raw_metric_noun)
    new_headline = template.format(metric=metric_noun, subject=subject)
    # growth_concentration names the entity when the authority already did.
    if archetype == "growth_concentration":
        prior = getattr(authority, "headline", "") or ""
        if " in " in prior:
            new_headline = new_headline + prior[prior.index(" in "):]

    clause_actors = _actor_clause(actors)
    if clause_actors:
        grounding = (f"Across {clause_actors}, {enrichment.get('metricNoun') or 'performance'} "
                     f"{direction} over the period.")
    else:
        grounding = f"{metric_noun} {direction} over the period."

    prior_pos = (getattr(authority, "executive_position", "") or "").strip()
    # Lead with the domain-grounded sentence, keep the canonical position after it.
    grounded_pos = grounding + ((" " + prior_pos) if prior_pos else "")

    authority.headline = new_headline
    authority.executive_position = grounded_pos
    report.update({"grounded": True, "domain": enrichment.get("domain"),
                   "after": new_headline})
    return report
