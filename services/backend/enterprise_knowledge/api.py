"""
Knowledge API (Phase 48B) — the single entry point the rest of the platform calls.

``resolve(schema)`` runs the pipeline: load packs (org-scoped) → resolve domain → map every
column to a concept with confidence → return a :class:`KnowledgeProfile` (a superset of today's
DomainProfile). Nothing here mutates the schema or touches the parser; the result is advisory
metadata, exactly like ``model.enrichment`` is today.
"""

from __future__ import annotations

from .index import ConceptIndex
from .loader import KnowledgePack, KnowledgeStore, get_store
from .mapper import map_columns
from .models import KnowledgeProfile, SchemaColumn, SchemaInput
from .resolver import resolve_domain

# Per-pack index cache (tiny; rebuilt on reset_indexes()).
_INDEX_CACHE: dict[str, ConceptIndex] = {}


def reset_indexes() -> None:
    _INDEX_CACHE.clear()


def _index_for(pack: KnowledgePack) -> ConceptIndex:
    idx = _INDEX_CACHE.get(pack.key)
    if idx is None:
        idx = ConceptIndex(pack)
        _INDEX_CACHE[pack.key] = idx
    return idx


def _resolve(schema: SchemaInput,
             candidates: list[tuple[KnowledgePack, ConceptIndex]]) -> KnowledgeProfile:
    res = resolve_domain(candidates, schema)
    if res is None:
        return KnowledgeProfile(org=schema.org, business_unit="", domain="generic",
                                label="Business Performance", confidence=0.0,
                                signals=["no knowledge packs available"])
    rd, pack, index = res
    mappings = map_columns(index, schema, rd.confidence)
    return KnowledgeProfile(
        org=pack.org, business_unit=pack.business_unit,
        domain=rd.domain, label=rd.label, confidence=rd.confidence,
        mappings=mappings, resolved=rd, signals=rd.signals)


def resolve(schema: SchemaInput) -> KnowledgeProfile:
    """Resolve against the process-wide (cached, gated) knowledge store."""
    store = get_store()
    candidates = [(p, _index_for(p)) for p in store.packs_for_org(schema.org)]
    return _resolve(schema, candidates)


def resolve_with_store(schema: SchemaInput, store: KnowledgeStore) -> KnowledgeProfile:
    """Resolve against an explicit store (the authoring path: a freshly-dropped pack tree, a
    custom org, a test fixture) — fresh indexes, no shared cache. Proves a pack works end-to-end
    before it's promoted into the live tree."""
    candidates = [(p, ConceptIndex(p)) for p in store.packs_for_org(schema.org)]
    return _resolve(schema, candidates)


def resolve_columns(columns: list[str], tables: list[str] | None = None,
                    roles: dict[str, str] | None = None, org: str = "generic") -> KnowledgeProfile:
    """Convenience wrapper from plain column names (+ optional roles) to a profile."""
    roles = roles or {}
    schema = SchemaInput(
        columns=[SchemaColumn(name=c, role=roles.get(c)) for c in columns],
        tables=tables or [], org=org)
    return resolve(schema)
