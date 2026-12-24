"""
Enterprise Knowledge Layer (Phase 48B).

A deterministic, file-driven business-ontology layer that gives the platform domain vocabulary
before the structural pipeline runs. It reads knowledge packs from ``knowledge/`` (org → business
unit, with ``core/`` inheritance), resolves a schema's domain, and maps columns to business
concepts with a confidence + reason for each — no LLM, no document RAG.

Additive and non-invasive: the output is advisory metadata, and every concept carries a
``concept_role`` inside the existing ``ConceptRole`` enum (the Compatibility Bridge), so nothing
downstream changes. The existing ``semantic_enrichment`` signatures remain the live path; this
layer is built alongside and proven in isolation.

Public API:
    resolve(SchemaInput) -> KnowledgeProfile
    resolve_columns(columns, tables=, roles=, org=) -> KnowledgeProfile
    to_domain_profile_dict(profile, pack)  # legacy-shape projection
    validate_store()                       # the `knowledge validate` gate
    get_store() / reload_store()
"""

from __future__ import annotations

from .api import reset_indexes, resolve, resolve_columns, resolve_with_store
from .authoring import PACK_FILES, pack_structure, scaffold_pack, validate_path
from .bridge import is_valid_role, to_domain_profile_dict
from .embedding import (
    EmbeddingProvider, NullEmbeddingProvider, RealEmbeddingProvider,
    default_provider, reset_default_provider,
)
from .embedding_index import build_all as build_embedding_index, index_status
from .explain import explain_columns
from .checks import ValidationIssue, errors, has_errors, validate_core, validate_pack
from .loader import KnowledgeStore, get_store, reload_store
from .models import (
    Concept, ConceptMapping, KnowledgePack, KnowledgeProfile,
    ResolvedDomain, SchemaColumn, SchemaInput,
)
from .validate import validate_store, validate_tree

__all__ = [
    # resolution
    "resolve", "resolve_with_store", "resolve_columns", "reset_indexes",
    # bridge
    "to_domain_profile_dict", "is_valid_role",
    # store / loading
    "get_store", "reload_store", "KnowledgeStore",
    # validation
    "validate_store", "validate_tree", "validate_pack", "validate_core",
    "ValidationIssue", "errors", "has_errors",
    # authoring framework
    "scaffold_pack", "validate_path", "pack_structure", "PACK_FILES",
    # semantic embedding retrieval (Phase 53)
    "EmbeddingProvider", "NullEmbeddingProvider", "RealEmbeddingProvider",
    "default_provider", "reset_default_provider",
    "build_embedding_index", "index_status", "explain_columns",
    # contracts
    "Concept", "ConceptMapping", "KnowledgePack", "KnowledgeProfile",
    "ResolvedDomain", "SchemaColumn", "SchemaInput",
]
