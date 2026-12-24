"""
Draft Knowledge Pack assembly (Phase 50, Part 6).

Assemble the discovered concepts / KPIs / dimensions / relationships into a complete, *valid*
draft pack (all 9 files) marked ``status = draft`` — and write it to a staging tree without ever
touching the live knowledge root. The draft is built to pass the EKL validator with zero errors so
the approval pipeline can promote it unchanged; aliases are de-duplicated against the validator's
own normalisation so an auto-generated alias never makes a pack ambiguous.

Deterministic: no timestamps from the clock, no randomness — the same artifact yields byte-identical
files.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from enterprise_knowledge.index import norm
from enterprise_knowledge.loader import knowledge_root

from . import narrative as narr
from .extract import Extraction
from .models import AnalyzedSchema, DraftPack, DraftRelationship
from .relationships import business_relationships, structural_relationships

_FIXED_TS = "1970-01-01T00:00:00Z"   # deterministic placeholder; the reviewer sets real dates


def build_pack(org: str, business_unit: str, analyzed: AnalyzedSchema,
               extraction: Extraction, relationships: list[DraftRelationship]) -> DraftPack:
    domain = extraction.domain if extraction.confidence >= 0.45 else business_unit
    label = extraction.label if extraction.confidence >= 0.45 else business_unit.title()

    pack = DraftPack(
        org=org, business_unit=business_unit, domain=domain, label=label,
        source_kind=analyzed.source_kind, inherits=list(extraction.inherits),
        table_tokens=sorted({t.lower() for t in analyzed.entities}),
        concepts=list(extraction.concepts), kpis=list(extraction.kpis),
        dimensions=list(extraction.dimensions),
        relationships=business_relationships(relationships))

    _dedup_aliases(pack)
    pack.business_rules = _draft_business_rules(pack)
    pack.glossary = _draft_glossary(pack)
    pack.narratives = narr.draft_narratives(domain, analyzed)
    pack.concept_phrases = {c.id: narr.concept_phrase(c.concept_role, c.polarity)
                            for c in pack.concepts
                            if narr.concept_phrase(c.concept_role, c.polarity)}
    return pack


def _dedup_aliases(pack: DraftPack) -> None:
    """Ensure no two own concepts claim the same (normalised) alias/name — which the EKL validator
    would reject as a duplicate. Concept ids in sorted order win; later collisions are dropped."""
    claimed: dict[str, str] = {}
    for c in pack.concepts:
        claimed.setdefault(norm(c.name), c.id)
        claimed.setdefault(norm(c.id), c.id)
    for c in sorted(pack.concepts, key=lambda x: x.id):
        kept = []
        for a in c.aliases:
            k = norm(a)
            if not k or k == norm(c.name):
                continue
            owner = claimed.get(k)
            if owner is None:
                claimed[k] = c.id
                kept.append(a)
            elif owner == c.id:
                kept.append(a)
            # else: claimed by another concept → drop this alias
        c.aliases = kept


def _draft_business_rules(pack: DraftPack) -> list[dict]:
    rules: list[dict] = []
    for c in pack.concepts:
        if c.entity_type != "measure":
            continue
        if c.unit == "percent":
            rules.append({"id": f"{c.id}_bounds", "concept": c.id,
                          "expression": f"0 <= {c.id} <= 1", "severity": "warning",
                          "message": f"{c.name} is a percentage and should fall within 0–100%."})
        elif c.polarity == "higher_is_better":
            rules.append({"id": f"{c.id}_non_negative", "concept": c.id,
                          "expression": f"{c.id} >= 0", "severity": "warning",
                          "message": f"{c.name} should not be negative."})
    return rules


def _draft_glossary(pack: DraftPack) -> list[dict]:
    return [{"term": c.name,
             "definition": c.meaning or "Draft definition required — reviewer to complete.",
             "concept": c.id}
            for c in pack.concepts]


# ── write to a staging tree ──────────────────────────────────────────────────
def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _ensure_shared_tree(root: Path) -> None:
    """Make a fresh staging tree self-contained by copying the shared ``core/`` and ``_shared/``
    from the live knowledge root, so a draft that inherits core modules validates in isolation.
    Read-only copy; the live tree is never touched. Skipped if the staging root already has core."""
    live = knowledge_root()
    if live == root:
        return
    for shared in ("core", "_shared"):
        src, dst = live / shared, root / shared
        if src.is_dir() and not dst.exists():
            shutil.copytree(src, dst)


def _meta(pack: DraftPack) -> dict:
    return {
        "pack_id": pack.key, "version": "0.1.0-draft", "compatibility_version": "ekl-1",
        "status": "draft",
        "description": f"Auto-acquired draft from a {pack.source_kind} artifact "
                       f"(Phase 50). Requires business review before approval.",
        "source_kind": pack.source_kind, "generated_by": "knowledge_acquisition",
        "owner": "unassigned", "reviewer": None, "approved_by": None,
        "created_at": _FIXED_TS, "updated_at": _FIXED_TS, "last_review": None,
        "next_review_due": None, "embedding_model": None, "checksum": None,
        "vectors_checksum": None,
        "deprecation_status": {"deprecated": False, "superseded_by": None, "sunset_date": None},
    }


def write_pack(pack: DraftPack, root: Path | str, *,
               structural: list[DraftRelationship] | None = None) -> Path:
    """Write the 9 pack files plus a ``_review.json`` sidecar into the staging tree. Returns the
    business-unit directory. Never writes into the live knowledge root unless the caller passes it."""
    root = Path(root)
    _ensure_shared_tree(root)
    org_dir = root / "organizations" / pack.org
    org_dir.mkdir(parents=True, exist_ok=True)
    manifest = org_dir / "_organization.json"
    if not manifest.is_file():
        _write_json(manifest, {"id": pack.org, "display_name": pack.org.replace("_", " ").title(),
                               "locale": "en", "currency": "USD", "default_units": "metric",
                               "fallback_org": None if pack.org == "generic" else "generic",
                               "knowledge_version": "0.1"})
    bu = org_dir / pack.business_unit
    bu.mkdir(parents=True, exist_ok=True)

    _write_json(bu / "ontology.json", {
        "domain": pack.domain, "label": pack.label, "inherits": pack.inherits,
        "table_tokens": pack.table_tokens,
        "concepts": [c.to_ontology() for c in pack.concepts]})
    _write_json(bu / "kpis.json", {"domain": pack.domain, "kpis": [k.to_kpi() for k in pack.kpis]})
    _write_json(bu / "dimensions.json",
                {"domain": pack.domain, "dimensions": [d.to_dimension() for d in pack.dimensions]})
    _write_json(bu / "relationships.json",
                {"domain": pack.domain, "relationships": [r.to_relationship() for r in pack.relationships]})
    _write_json(bu / "synonyms.json", {"domain": pack.domain, "synonyms": {}})
    _write_json(bu / "business_rules.json", {"domain": pack.domain, "rules": pack.business_rules})
    narratives = dict(pack.narratives)
    if pack.concept_phrases:
        narratives["concept_phrases"] = pack.concept_phrases
    _write_json(bu / "narratives.json", narratives)
    _write_json(bu / "glossary.json", {"domain": pack.domain, "terms": pack.glossary})
    _write_json(bu / "_meta.json", _meta(pack))

    # review sidecar (Part 7) — not part of the validated pack; for the analyst only
    from .review import build_review
    review = build_review(pack, structural=structural or [])
    _write_json(bu / "_review.json", review.to_dict())
    return bu
