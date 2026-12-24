"""
Knowledge Diff (Phase 50, Part 9).

Deterministic comparison between an existing (approved) pack and a new draft, so a reviewer can
approve changes individually: added/removed concepts, added/removed KPIs, changed aliases, changed
narratives, added/removed relationships. Pure set/dict math; no AI.
"""

from __future__ import annotations

from enterprise_knowledge.loader import KnowledgePack

from .models import DiffReport, DraftPack


def _existing_aliases(pack: KnowledgePack) -> dict[str, set[str]]:
    return {cid: set(c.aliases) for cid, c in pack.concepts.items() if c.source_module == "own"}


def _draft_aliases(draft: DraftPack) -> dict[str, set[str]]:
    return {c.id: set(c.aliases) for c in draft.concepts}


def _existing_rels(pack: KnowledgePack) -> set[tuple[str, str, str]]:
    return {(r.get("from"), r.get("to"), r.get("type")) for r in pack.relationships}


def _draft_rels(draft: DraftPack) -> set[tuple[str, str, str]]:
    return {(r.source, r.target, r.type) for r in draft.relationships}


def diff_pack(existing: KnowledgePack, draft: DraftPack) -> DiffReport:
    ex_concepts = {cid for cid, c in existing.concepts.items() if c.source_module == "own"}
    dr_concepts = {c.id for c in draft.concepts}

    ex_kpis = {k.get("concept") for k in existing.kpis}
    dr_kpis = {k.concept for k in draft.kpis}

    ex_al, dr_al = _existing_aliases(existing), _draft_aliases(draft)
    changed_aliases: dict[str, dict] = {}
    for cid in ex_al.keys() & dr_al.keys():
        added = sorted(dr_al[cid] - ex_al[cid])
        removed = sorted(ex_al[cid] - dr_al[cid])
        if added or removed:
            changed_aliases[cid] = {"added": added, "removed": removed}

    ex_narr = {k for k, v in existing.narratives.items() if v and k != "domain"}
    dr_narr = {k for k, v in draft.narratives.items() if v and k != "domain"}
    changed_narratives = sorted(ex_narr ^ dr_narr)

    ex_rels, dr_rels = _existing_rels(existing), _draft_rels(draft)

    return DiffReport(
        pack=draft.key,
        added_concepts=sorted(dr_concepts - ex_concepts),
        removed_concepts=sorted(ex_concepts - dr_concepts),
        added_kpis=sorted(dr_kpis - ex_kpis),
        removed_kpis=sorted(ex_kpis - dr_kpis),
        changed_aliases=changed_aliases,
        changed_narratives=changed_narratives,
        added_relationships=[f"{a}->{b} ({t})" for (a, b, t) in sorted(dr_rels - ex_rels)],
        removed_relationships=[f"{a}->{b} ({t})" for (a, b, t) in sorted(ex_rels - dr_rels)])
