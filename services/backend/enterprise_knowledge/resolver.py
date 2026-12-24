"""
Domain Resolver (Phase 48B).

Given an extracted schema and a set of candidate packs (org-scoped, with the ``generic`` org
appended as fallback), score each by how much of the schema it explains — column alias/token
hits + table-token hits — and pick the best. Below a confidence gate the winner is returned but
marked not-confident, so downstream treats it exactly like today's ``generic`` fallback.

The embedding vote from the architecture is present structurally but contributes nothing under
the default NullEmbeddingProvider (indexes carry no vectors). Pure lexical + table evidence today.
"""

from __future__ import annotations

import math

from .index import ConceptIndex, _singular, content_tokens, norm
from .models import KnowledgePack, ResolvedDomain, SchemaInput

_SATURATION = 8.0
_TABLE_HIT = 1.5
_COLUMN_HIT = 1.0
_TOKEN_HIT = 0.85    # a fuzzy token overlap is weaker evidence than an EXACT alias hit
_MIN_CONFIDENCE = 0.45
_TOKEN_MIN = 0.5      # symmetric-overlap score needed to count a column as "explained"


def _symmetric_overlap(index: ConceptIndex, column: str) -> float:
    """Symmetric Ochiai/cosine token overlap (``|inter| / sqrt(|col| * |toks|)``), used ONLY to
    rank candidate packs against each other (see ``_rank_strength``/``_rank_score_pack`` below) —
    never to compute the reported domain confidence or the score fed to column-to-KPI mapping.

    RC1 (Defect D-01, Phase 66A): the directional ratio (``ConceptIndex.match_token``,
    ``|inter| / |col|``) let a column reducing to one common word (e.g. Chinook's "Company",
    "BillingState") saturate to a spurious 1.0 "match" against ANY concept whose (often large)
    alias set happened to contain that one generic word, with no penalty for how large/generic the
    concept's own vocabulary was — occasionally letting the WRONG pack outscore the right one on a
    vocabulary-poor dataset (confirmed: Superstore scored `hpcl_supply_chain` above `retail`). The
    symmetric measure divides by both set sizes, fixing that comparison.

    Kept as a second, ranking-only scoring pass rather than a change to ``_column_strength``/
    ``_score_pack`` (which still use the original directional formula, via ``ConceptIndex.
    match_token``, unchanged): reusing this formula for the REPORTED score also regressed a real,
    previously-passing column-to-KPI mapping (Northwind logistics' ``Shipping_Loss`` →
    ``shipment_loss_rate``), because that score doubles as ``domain_confidence`` fed into
    ``confidence.compose()`` for every column mapping (``mapper.py``) — a calibrated, independently
    -tested path this fix must not touch. Splitting "which pack wins" from "how confident are we,
    numerically" avoids that coupling entirely."""
    col = content_tokens(column)
    if not col:
        return 0.0
    best = 0.0
    for toks in index.token_sets.values():
        if not toks:
            continue
        inter = col & toks
        if not inter:
            continue
        overlap = len(inter) / math.sqrt(len(col) * len(toks))
        if overlap > best:
            best = overlap
    return best


def _column_strength(index: ConceptIndex, column: str) -> float:
    """How strongly this pack explains a column: 1.0 for an EXACT alias/concept hit, a smaller
    _TOKEN_HIT for a fuzzy token overlap, 0.0 for none. Weighting exact above fuzzy is a
    precision-first tie-break: when two packs explain the same NUMBER of columns, the one whose
    evidence is exact (e.g. logistics' verbatim 'throughput_volume') outranks one relying on
    spurious token overlaps (e.g. 'throughput_volume' ~ 'sales_volume' on 'volume'). Deterministic,
    no load-order dependence. This is the REPORTED score (confidence, column_hits) — unchanged
    directional formula, so ``domain_confidence`` stays calibrated for ``mapper.py``'s composition."""
    if index.match_exact(column):
        return _COLUMN_HIT
    tok = index.match_token(column)
    return _TOKEN_HIT if (tok and tok[1] >= _TOKEN_MIN) else 0.0


def _rank_strength(index: ConceptIndex, column: str) -> float:
    """Same shape as ``_column_strength`` but using the symmetric overlap — for candidate
    RANKING only (deciding which pack wins), never for the reported confidence number."""
    if index.match_exact(column):
        return _COLUMN_HIT
    return _TOKEN_HIT if _symmetric_overlap(index, column) >= _TOKEN_MIN else 0.0


def _table_words(schema: SchemaInput) -> set[str]:
    """Word set of table names (with singular forms), so token matching is word-boundary —
    never a substring (e.g. table token 'line' must NOT match 'pipeline')."""
    words: set[str] = set()
    for t in schema.tables:
        for w in norm(t).split():
            words.add(w)
            words.add(_singular(w))
    return words


def _score_pack(pack: KnowledgePack, index: ConceptIndex, schema: SchemaInput,
                table_words: set[str], *, strength=_column_strength) -> tuple[float, list[str]]:
    col_strength = sum(strength(index, c.name) for c in schema.columns)
    col_hits = sum(1 for c in schema.columns if strength(index, c.name) > 0.0)
    table_hits = sum(1 for t in pack.table_tokens
                     if t in table_words or _singular(t) in table_words)
    score = col_strength + _TABLE_HIT * table_hits
    signals: list[str] = []
    if table_hits:
        signals.append(f"tables matched: {table_hits}")
    if col_hits:
        signals.append(f"columns explained: {col_hits}/{len(schema.columns)}")
    return score, signals


def resolve_domain(candidates: list[tuple[KnowledgePack, ConceptIndex]],
                   schema: SchemaInput) -> tuple[ResolvedDomain, KnowledgePack, ConceptIndex] | None:
    if not candidates:
        return None
    table_words = _table_words(schema)

    # Two parallel scoring passes per candidate: `rank_score` (symmetric overlap) decides which
    # pack WINS (RC1 D-01 fix); `s`/`signals` (original directional overlap, unchanged) is what
    # gets reported as confidence and fed to column-to-KPI mapping, preserving that calibration.
    scored = []
    for pack, index in candidates:
        s, signals = _score_pack(pack, index, schema, table_words)
        rank_score, _ = _score_pack(pack, index, schema, table_words, strength=_rank_strength)
        scored.append((pack, index, s, signals, rank_score))
    scored.sort(key=lambda x: x[4], reverse=True)

    best_pack, best_index, best_score, best_signals, _ = scored[0]
    confidence = round(min(best_score / _SATURATION, 1.0), 2)
    alts = [(p.domain, round(sc, 2)) for p, _, sc, _, _ in scored[1:4] if sc > 0]

    if best_score < 2.0 or confidence < _MIN_CONFIDENCE:
        # Not enough evidence — return the best guess but flag it weak (treated as generic).
        signals = [f"insufficient domain evidence (best='{best_pack.domain}' score {best_score:.1f})"]
        rd = ResolvedDomain(org=best_pack.org, business_unit=best_pack.business_unit,
                            domain="generic", label="Business Performance",
                            confidence=confidence, signals=signals, alternatives=alts)
        return rd, best_pack, best_index

    rd = ResolvedDomain(org=best_pack.org, business_unit=best_pack.business_unit,
                        domain=best_pack.domain, label=best_pack.label,
                        confidence=confidence, signals=best_signals, alternatives=alts)
    return rd, best_pack, best_index
