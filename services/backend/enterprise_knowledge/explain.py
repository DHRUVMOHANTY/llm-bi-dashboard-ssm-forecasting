"""
Embedding Explainability (Phase 53).

Every embedding-assisted resolution is fully auditable: for a column we expose the deterministic
retrieval path taken (exact alias/concept → token overlap → embedding), and — always — the Top-K
semantic candidates with cosine similarity, the winning concept, the rejected concepts, the final
confidence and the knowledge pack. No hidden decisions.

This is a read-only reporting layer over the existing index/resolver — it changes no resolution
behaviour. ``embedding search proposes; the resolver decides`` (the same compose()+TAU_HIGH gate the
mapper uses is reported here).
"""

from __future__ import annotations

from .api import _index_for
from .confidence import TAU_EMBED, TAU_HIGH, compose
from .loader import get_store
from .models import SchemaColumn, SchemaInput
from .resolver import resolve_domain

_TOKEN_MIN = 0.5


def explain_columns(columns: list[str], *, org: str = "generic",
                    tables: list[str] | None = None,
                    roles: dict[str, str] | None = None, k: int = 5) -> dict:
    """Explain how each column resolves against the chosen knowledge pack."""
    store = get_store()
    schema = SchemaInput(
        columns=[SchemaColumn(name=c, role=(roles or {}).get(c)) for c in columns],
        tables=tables or [], org=org)
    candidates = [(p, _index_for(p)) for p in store.packs_for_org(org)]
    res = resolve_domain(candidates, schema)
    if res is None:
        return {"resolved": False, "reason": "no knowledge packs available", "columns": []}
    rd, pack, index = res
    return {
        "resolved": True, "org": pack.org, "businessUnit": pack.business_unit,
        "domain": rd.domain, "domainConfidence": round(rd.confidence, 3),
        "modelId": getattr(index.provider, "model_id", None),
        "embeddingsActive": index._vectors is not None,
        "columns": [_explain_one(index, pack, c, rd.confidence, k) for c in columns],
    }


def _cand(index, pack, cid: str, sim: float) -> dict:
    c = index.concept(cid)
    return {
        "concept": cid, "name": (c.name if c else cid),
        "conceptRole": (c.concept_role if c else None),
        "similarity": round(sim, 4), "knowledgePack": pack.key,
        "businessMeaning": (c.meaning if c else ""),
        "aliasesMatched": (list(c.aliases) if c else []),
    }


def _explain_one(index, pack, column: str, dc: float, k: int) -> dict:
    exact = index.match_exact(column)
    token = index.match_token(column)
    topk = index.match_embedding_topk(column, k)             # [(cid, cosine), …] best-first

    # Mirror the mapper: exact short-circuits; otherwise rank token vs embedding by confidence.
    cands = []
    if exact:
        cands = [("exact_alias_or_concept", exact, "alias", 1.0)]
    else:
        if token and token[1] >= _TOKEN_MIN:
            cands.append(("token_overlap", token[0], "token", token[1]))
        if topk and topk[0][1] >= TAU_EMBED:
            cands.append(("embedding", topk[0][0], "embedding", topk[0][1]))

    path, winner, method, sim = "OTHER", None, None, None
    confidence, resolved, role, winner_name = 0.0, False, None, None
    if cands:
        ranked = []
        for p, cid, m, raw in cands:
            c = index.concept(cid)
            conf = compose(method=m, raw=raw, domain_confidence=dc,
                           structural_agreement=True, importance=(c.importance if c else 0.5))
            ranked.append((conf, p, cid, m, raw, c))
        confidence, path, winner, method, sim, c = max(ranked, key=lambda r: r[0])
        resolved = confidence >= TAU_HIGH
        role = c.concept_role if c else None
        winner_name = c.name if c else None

    topk_cands = [_cand(index, pack, cid, s) for cid, s in topk]
    rejected = [t for t in topk_cands if t["concept"] != winner]
    return {
        "column": column,
        "resolutionPath": path,
        "winningConcept": winner,
        "winningName": winner_name,
        "conceptRole": role,
        "similarity": (round(sim, 4) if sim is not None else None),
        "confidence": round(confidence, 4),
        "resolved": resolved,
        "knowledgePack": pack.key,
        "topK": topk_cands,
        "rejectedConcepts": rejected,
    }
