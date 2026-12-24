"""
Knowledge Pack authoring framework (Phase 48D).

This is what makes the platform *knowledge-driven instead of code-driven*: a new business domain
is added by **authoring a pack**, never by editing backend code. The lifecycle is:

    scaffold ─▶ author ─▶ validate ─▶ (approve) ─▶ discover ─▶ register ─▶ resolve

  • :data:`PACK_FILES`   — the canonical 9-file pack contract (what each file is for).
  • :func:`scaffold_pack` — write a complete, **valid** skeleton pack into a knowledge tree
    (creates the org manifest if missing). The author then fills in the real business content.
  • :func:`validate_path` — run the full validator over a tree before approving/shipping.

CLI::

    python -m enterprise_knowledge.authoring new   <root> <org> <bu> <domain> [label]
    python -m enterprise_knowledge.authoring check  [root]

No code is generated and nothing is registered automatically here — registration happens by the
loader globbing the tree (``loader.py``); this module only helps an author produce a pack the
loader will accept.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .checks import errors, has_errors
from .validate import validate_tree

# The canonical pack contract. ``required`` files must exist for a production pack; the rest are
# optional but recommended (a pack with only ontology.json is still valid and loadable).
PACK_FILES: dict[str, dict] = {
    "_meta.json": {"required": True,
                   "purpose": "Lifecycle metadata: version, status, ownership, compatibility."},
    "ontology.json": {"required": True,
                      "purpose": "The concept catalog — the heart of the pack. Each concept "
                                 "carries a concept_role inside the ConceptRole bridge enum."},
    "kpis.json": {"required": False,
                  "purpose": "Headline KPIs: concept + direction (higher/lower_is_better) + format."},
    "dimensions.json": {"required": False,
                        "purpose": "Analysis dimensions and their drill hierarchies."},
    "relationships.json": {"required": False,
                          "purpose": "Advisory business relationships between concepts (drives/"
                                     "reduces/…). Never used for SQL or governance."},
    "synonyms.json": {"required": False,
                      "purpose": "Surface-form → concept-id fast-path aliases."},
    "business_rules.json": {"required": False,
                           "purpose": "Advisory sanity rules (e.g. margin ≥ 0) with a severity."},
    "narratives.json": {"required": False,
                       "purpose": "Domain vocabulary for grounding prose (subject/actor nouns)."},
    "glossary.json": {"required": False,
                     "purpose": "Plain-language business term definitions for the domain."},
}


def pack_structure() -> dict[str, dict]:
    """The pack contract, for docs/UX/tests."""
    return {k: dict(v) for k, v in PACK_FILES.items()}


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def ensure_org(root: Path, org: str, *, display_name: str | None = None,
               currency: str = "USD", locale: str = "en") -> Path:
    """Create ``organizations/<org>/_organization.json`` if absent. Returns the org dir."""
    org_dir = root / "organizations" / org
    org_dir.mkdir(parents=True, exist_ok=True)
    manifest = org_dir / "_organization.json"
    if not manifest.is_file():
        _write_json(manifest, {
            "id": org,
            "display_name": display_name or org.replace("_", " ").title(),
            "locale": locale, "currency": currency, "default_units": "metric",
            "fallback_org": None if org == "generic" else "generic",
            "knowledge_version": "0.1",
        })
    return org_dir


def scaffold_pack(root: Path | str, org: str, bu: str, domain: str,
                  label: str | None = None) -> Path:
    """Write a complete, valid skeleton pack (all 9 files) under
    ``<root>/organizations/<org>/<bu>/``. Returns the business-unit directory.

    The skeleton ships ONE placeholder concept so it validates and loads immediately; the author
    replaces it with the real ontology. Inheritance defaults to the shared core modules.
    """
    root = Path(root)
    label = label or domain.replace("_", " ").title()
    ensure_org(root, org)
    bu_dir = root / "organizations" / org / bu
    bu_dir.mkdir(parents=True, exist_ok=True)

    _write_json(bu_dir / "ontology.json", {
        "domain": domain, "label": label,
        "inherits": ["core/time", "core/geography", "core/finance"],
        "table_tokens": [bu],
        "concepts": [
            {"id": "example_metric", "name": "Example Metric",
             "aliases": [f"{domain}_example", "example_value"],
             "meaning": f"Placeholder {domain} measure — replace with a real business concept.",
             "entity_type": "measure", "aggregation": "sum", "unit": "count",
             "polarity": "higher_is_better", "importance": 0.5,
             "concept_role": "quantity", "related": []},
        ],
    })
    _write_json(bu_dir / "_meta.json", {
        "pack_id": f"{org}/{bu}", "version": "0.1.0", "compatibility_version": "ekl-1",
        "status": "draft", "owner": "unassigned", "reviewer": None, "approved_by": None,
        "created_at": "1970-01-01T00:00:00Z", "updated_at": "1970-01-01T00:00:00Z",
        "last_review": None, "next_review_due": None,
        "embedding_model": None, "checksum": None, "vectors_checksum": None,
        "deprecation_status": {"deprecated": False, "superseded_by": None, "sunset_date": None},
    })
    _write_json(bu_dir / "kpis.json", {"domain": domain, "kpis": []})
    _write_json(bu_dir / "dimensions.json", {"domain": domain, "dimensions": []})
    _write_json(bu_dir / "relationships.json", {"domain": domain, "relationships": []})
    _write_json(bu_dir / "synonyms.json", {"domain": domain, "synonyms": {}})
    _write_json(bu_dir / "business_rules.json", {"domain": domain, "rules": []})
    _write_json(bu_dir / "narratives.json", {
        "domain": domain, "subject_singular": f"the {domain} business",
        "subject_plural": "operations", "metric_noun": "performance", "actor_terms": [],
    })
    _write_json(bu_dir / "glossary.json", {"domain": domain, "terms": []})
    return bu_dir


def validate_path(root: Path | str | None = None) -> list:
    """Validate the full tree at ``root`` (default: shipped ``knowledge/``). Returns all issues."""
    return validate_tree(root)


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print("usage:\n"
              "  python -m enterprise_knowledge.authoring new <root> <org> <bu> <domain> [label]\n"
              "  python -m enterprise_knowledge.authoring check [root]")
        return 2
    cmd, rest = argv[0], argv[1:]

    if cmd == "new":
        if len(rest) < 4:
            print("new requires: <root> <org> <bu> <domain> [label]")
            return 2
        root, org, bu, domain = rest[0], rest[1], rest[2], rest[3]
        label = rest[4] if len(rest) > 4 else None
        bu_dir = scaffold_pack(root, org, bu, domain, label)
        print(f"scaffolded pack at {bu_dir}")
        issues = validate_path(root)
        print(f"validation: {len(errors(issues))} error(s) on the new tree.")
        return 1 if has_errors(issues) else 0

    if cmd == "check":
        root = rest[0] if rest else None
        issues = validate_path(root)
        for i in issues:
            print(i)
        errs = errors(issues)
        print(f"\nknowledge check: {len(issues)} issue(s), {len(errs)} error(s).")
        return 1 if errs else 0

    print(f"unknown command '{cmd}'")
    return 2


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
