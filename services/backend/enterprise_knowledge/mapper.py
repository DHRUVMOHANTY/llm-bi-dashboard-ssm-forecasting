"""
Concept Mapper (Phase 48B) — the "MonthlyCharges → Recurring Revenue" path.

Per column, hybrid retrieval, precision-first:

    1. EXACT alias/synonym   (lexical, sim 1.0)
    2. TOKEN overlap         (normalized tokens, sim = overlap)
    3. EMBEDDING fallback    (cosine ≥ TAU_EMBED) — dormant under NullEmbeddingProvider
    4. STRUCTURAL agreement  (schema role vs concept entity type) — caps a bad fit
    5. else UNRESOLVED       (column passes through untouched; nothing downstream changes)

No LLM. Every mapping carries method, similarity, confidence and a human-readable reason.
"""

from __future__ import annotations

from . import confidence as conf
from .index import ConceptIndex
from .models import ConceptMapping, SchemaColumn, SchemaInput

_TOKEN_MIN = 0.5   # minimum token overlap to even consider a token match

# schema_discovery SemanticRole → concept entity_type, for the agreement check.
_ROLE_TO_KIND = {"measure": "measure", "dimension": "dimension", "time": "time"}


def _structural_agreement(col: SchemaColumn, entity_type: str) -> bool:
    if not col.role:
        return True  # unknown role → don't penalize
    mapped = _ROLE_TO_KIND.get(col.role)
    if mapped is None:
        # identifier / descriptive / boolean / unknown: only disagree when the concept is a
        # measure (never let an id-like column become a KPI).
        return entity_type != "measure"
    return mapped == entity_type


def _candidates(index: ConceptIndex, column: str) -> list[tuple[str, str, float]]:
    """The deterministic candidate list for a column. An EXACT alias/concept hit short-circuits
    (it is definitive, sim 1.0). Otherwise BOTH the token-overlap and the embedding candidate are
    returned so the resolver can rank them by confidence (Phase 53) — a strong semantic match is
    no longer pre-empted by a weak token overlap."""
    hit = index.match_exact(column)
    if hit:
        return [(hit, "alias", 1.0)]
    cands: list[tuple[str, str, float]] = []
    tok = index.match_token(column)
    if tok and tok[1] >= _TOKEN_MIN:
        cands.append((tok[0], "token", tok[1]))
    emb = index.match_embedding(column)
    if emb and emb[1] >= conf.TAU_EMBED:
        cands.append((emb[0], "embedding", emb[1]))
    return cands


def map_columns(index: ConceptIndex, schema: SchemaInput,
                domain_confidence: float) -> list[ConceptMapping]:
    out: list[ConceptMapping] = []
    for col in schema.columns:
        cands = _candidates(index, col.name)
        if not cands:
            out.append(ConceptMapping(
                column=col.name, concept_id=None, concept_role=None, confidence=0.0,
                method="unresolved", reason="no alias/token/embedding match", resolved=False))
            continue

        # Confidence ranking → deterministic selection: compose every candidate, keep the best.
        scored = []
        for cid, method, raw in cands:
            concept = index.concept(cid)
            agree = _structural_agreement(col, concept.entity_type)
            c = conf.compose(method=method, raw=raw, domain_confidence=domain_confidence,
                             structural_agreement=agree, importance=concept.importance)
            scored.append((c, cid, method, raw, agree, concept))
        c, cid, method, raw, agree, concept = max(scored, key=lambda s: s[0])
        resolved = c >= conf.TAU_HIGH
        matched = (f"{raw:.2f}" if method == "embedding" else
                   f"{raw:.2f} overlap" if method == "token" else concept.name)
        reason = (f"{method} → {concept.name} ({concept.concept_role})"
                  + ("" if agree else "; structural role disagrees"))
        out.append(ConceptMapping(
            column=col.name,
            concept_id=cid if resolved else None,
            concept_role=concept.concept_role if resolved else None,
            confidence=c, method=method if resolved else "low_confidence",
            matched=matched, reason=reason, resolved=resolved))
    return out
