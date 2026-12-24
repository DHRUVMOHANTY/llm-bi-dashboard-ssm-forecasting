"""
Knowledge Store / Loader (Phase 48B).

Discovers and loads the knowledge tree by **globbing**, never a registry:

    knowledge/
      core/<module>/ontology.json                ← shared concept modules (inherited)
      organizations/<org>/_organization.json      ← an org (manifest present)
      organizations/<org>/<bu>/ontology.json       ← a business unit (ontology present)

For each business unit it flattens inheritance (``inherits: ["core/finance", …]``) into one
**effective** concept set — own concepts override inherited (most-specific wins), earlier-listed
modules win over later. The flattened set is what every other module reads, so resolution never
walks the inheritance chain at runtime.

Lifecycle gate (A5): only packs whose ``_meta.status == "approved"`` are loaded. A missing
``_meta.json`` defaults to ``approved`` for this slice. Malformed packs are skipped with a
logged reason — loading is fail-soft, never fatal.

Validation gate (Phase 48D): a registered store NEVER serves an invalid pack. After a pack is
composed, the deterministic validator (``checks.validate_pack``) runs; a pack with any
**error**-severity issue is rejected (logged, skipped) — "no runtime loading of invalid packs".
The authoring/CLI path builds the store with ``gate=False`` so the validator can still *report*
on the rejected packs.

Adding an org or BU = dropping a folder. No code changes.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from .checks import has_errors, validate_pack
from .models import Concept, KnowledgePack

_log = logging.getLogger(__name__)

# knowledge/ sits next to this package, under services/backend/.
_KNOWLEDGE_ROOT = Path(__file__).resolve().parent.parent / "knowledge"


def knowledge_root() -> Path:
    return _KNOWLEDGE_ROOT


def _read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (json.JSONDecodeError, OSError) as e:
        _log.warning("EKL: skipping unreadable knowledge file %s: %s", path, e)
        return None


def _read_list(path: Path, key: str) -> list[dict]:
    """Read an authoring file's top-level list (e.g. ``kpis.json`` → ``["kpis"]``)."""
    data = _read_json(path) or {}
    items = data.get(key, [])
    return [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []


def _parse_concept(d: dict, source_module: str) -> Concept | None:
    try:
        return Concept(
            id=str(d["id"]),
            name=str(d.get("name", d["id"])),
            aliases=tuple(str(a) for a in d.get("aliases", [])),
            meaning=str(d.get("meaning", "")),
            entity_type=str(d.get("entity_type", "measure")),
            aggregation=str(d.get("aggregation", "none")),
            unit=str(d.get("unit", "none")),
            polarity=str(d.get("polarity", "neutral")),
            importance=float(d.get("importance", 0.5)),
            concept_role=str(d.get("concept_role", "other")),
            related=tuple(str(r) for r in d.get("related", [])),
            source_module=source_module,
        )
    except (KeyError, TypeError, ValueError) as e:
        _log.warning("EKL: skipping malformed concept %r: %s", d.get("id", "?"), e)
        return None


class KnowledgeStore:
    """In-memory, lazily-built view over the knowledge tree."""

    def __init__(self, root: Path | None = None, gate: bool = True):
        self.root = root or _KNOWLEDGE_ROOT
        # gate=True (default, runtime): reject invalid packs so they're never served.
        # gate=False (authoring/CLI): keep them so the validator can report on them.
        self.gate = gate
        self._core: dict[str, list[Concept]] = {}        # "core/finance" → concepts
        self._packs: dict[str, KnowledgePack] = {}        # "org/bu" → pack
        self._rejected: dict[str, int] = {}               # "org/bu" → error count (gated out)
        self._loaded = False

    # ── discovery ───────────────────────────────────────────────────────────
    def load(self) -> "KnowledgeStore":
        self._core.clear()
        self._packs.clear()
        self._rejected.clear()
        self._load_core_modules()
        self._load_organizations()
        self._loaded = True
        _log.info("EKL: loaded %d core modules, %d packs from %s",
                  len(self._core), len(self._packs), self.root)
        return self

    def _load_core_modules(self) -> None:
        core_dir = self.root / "core"
        if not core_dir.is_dir():
            return
        for mod_dir in sorted(p for p in core_dir.iterdir() if p.is_dir()):
            data = _read_json(mod_dir / "ontology.json")
            if not data:
                continue
            name = f"core/{mod_dir.name}"
            concepts = [c for c in (_parse_concept(d, name) for d in data.get("concepts", [])) if c]
            self._core[name] = concepts

    def _load_organizations(self) -> None:
        orgs_dir = self.root / "organizations"
        if not orgs_dir.is_dir():
            return
        for org_dir in sorted(p for p in orgs_dir.iterdir() if p.is_dir()):
            if not (org_dir / "_organization.json").is_file():
                continue  # not an organization
            org = org_dir.name
            for bu_dir in sorted(p for p in org_dir.iterdir() if p.is_dir()):
                onto = _read_json(bu_dir / "ontology.json")
                if not onto:
                    continue  # not a business unit
                pack = self._build_pack(org, bu_dir.name, bu_dir, onto)
                if pack is not None:
                    self._packs[pack.key] = pack

    def _build_pack(self, org: str, bu: str, bu_dir: Path, onto: dict) -> KnowledgePack | None:
        meta = _read_json(bu_dir / "_meta.json") or {}
        status = str(meta.get("status", "approved"))

        inherits = [str(m) for m in onto.get("inherits", [])]

        # Effective concepts: own first (source="own"), then inherited modules in order,
        # skipping ids already present (most-specific / earliest wins).
        effective: dict[str, Concept] = {}
        own_ids: set[str] = set()
        for d in onto.get("concepts", []):
            c = _parse_concept(d, "own")
            if c and c.id not in effective:
                effective[c.id] = c
                own_ids.add(c.id)
        for module in inherits:
            for c in self._core.get(module, []):
                if c.id not in effective:
                    effective[c.id] = c  # already carries source_module = module

        synonyms = (_read_json(bu_dir / "synonyms.json") or {}).get("synonyms", {})
        narratives = _read_json(bu_dir / "narratives.json") or {}

        pack = KnowledgePack(
            org=org, business_unit=bu,
            domain=str(onto.get("domain", bu)), label=str(onto.get("label", bu.title())),
            status=status, inherits=inherits,
            table_tokens=[str(t) for t in onto.get("table_tokens", [])],
            concepts=effective, own_concept_ids=own_ids,
            synonyms={str(k): str(v) for k, v in synonyms.items()},
            narratives=narratives, meta=meta,
            kpis=_read_list(bu_dir / "kpis.json", "kpis"),
            dimensions=_read_list(bu_dir / "dimensions.json", "dimensions"),
            relationships=_read_list(bu_dir / "relationships.json", "relationships"),
            business_rules=_read_list(bu_dir / "business_rules.json", "rules"),
            glossary=_read_list(bu_dir / "glossary.json", "terms"),
        )

        # Validation gate (48D): never serve a pack with structural errors.
        issues = validate_pack(pack, set(self._core.keys()))
        if has_errors(issues):
            errs = [i for i in issues if i.severity == "error"]
            self._rejected[pack.key] = len(errs)
            if self.gate:
                _log.warning("EKL: rejecting invalid pack %s — %d error(s); first: %s",
                             pack.key, len(errs), errs[0].message if errs else "?")
                return None

        # Lifecycle gate (A5): the runtime only serves *approved* packs. Authoring/validation
        # mode (gate=False) keeps drafts so they can be validated before approval.
        if self.gate and status != "approved":
            _log.info("EKL: not serving non-approved pack %s/%s (status=%s)", org, bu, status)
            return None
        return pack

    # ── access ──────────────────────────────────────────────────────────────
    def _ensure(self) -> None:
        if not self._loaded:
            self.load()

    def core_modules(self) -> dict[str, list[Concept]]:
        self._ensure()
        return self._core

    def all_packs(self) -> list[KnowledgePack]:
        self._ensure()
        return list(self._packs.values())

    def packs_for_org(self, org: str) -> list[KnowledgePack]:
        """Org-scoped packs (A1), with the global ``generic`` org appended as fallback."""
        self._ensure()
        scoped = [p for p in self._packs.values() if p.org == org]
        if org != "generic":
            scoped += [p for p in self._packs.values() if p.org == "generic"]
        return scoped

    def get(self, org: str, bu: str) -> KnowledgePack | None:
        self._ensure()
        return self._packs.get(f"{org}/{bu}")

    def rejected(self) -> dict[str, int]:
        """Packs the validation gate refused, mapped to their error count (empty when gate=False)."""
        self._ensure()
        return dict(self._rejected)


# Process-wide singleton (cheap; the tree is tiny). reload() re-globs after a pack edit.
_STORE: KnowledgeStore | None = None


def get_store() -> KnowledgeStore:
    global _STORE
    if _STORE is None:
        _STORE = KnowledgeStore().load()
    return _STORE


def reload_store() -> KnowledgeStore:
    global _STORE
    _STORE = KnowledgeStore().load()
    return _STORE
