"""
Phase 43A — domain detection.

Scores every :class:`DomainSignature` against the model's tables, columns and inferred
concepts, then returns the best match as a :class:`DomainProfile`. Confidence is the
winning score normalised against a saturation point, gated so a weak/ambiguous match
falls back to ``generic`` (no override) rather than mislabelling the dataset.

Pure function of the model + annotations. No connector specifics, no I/O.
"""

from __future__ import annotations

import re

from semantic_model.models import SemanticModel

from .column_roles import _norm
from .domains import GENERIC, SIGNATURES, DomainSignature
from .models import ColumnAnnotation, ConceptRole, DomainProfile

# Confidence gate: below this, we don't trust the label enough to override anything.
_MIN_CONFIDENCE = 0.45
# Score at which we consider the match saturated (→ confidence 1.0).
_SATURATION = 8.0

_TABLE_HIT = 1.0
_COLUMN_HIT = 0.5
_DISTINCTIVE_BONUS = 1.5
_CONCEPT_BONUS = 0.4   # per matched preferred-KPI concept actually present


def _tokens(model: SemanticModel) -> tuple[set[str], set[str]]:
    """(table-name tokens, column-name tokens) — singularised, normalised word sets."""
    table_words: set[str] = set()
    col_words: set[str] = set()
    for e in model.entities:
        for raw in (e.table, e.name):
            for w in _norm(raw).split():
                table_words.add(w)
                table_words.add(_singular(w))
        for m in e.measures:
            col = m.ref.column if m.ref else m.name
            for w in _norm(col).split():
                col_words.add(w)
        for d in e.dimensions:
            for w in _norm(d.ref.column).split():
                col_words.add(w)
    return table_words, col_words


def _singular(w: str) -> str:
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def _token_present(token: str, words: set[str], raw_text: str) -> bool:
    """A KB token matches if it appears as a whole word/singular, or (for multiword
    tokens like 'order_item') as a normalised substring of any table/column name."""
    t = token.replace("_", " ")
    if " " in t:
        return t in raw_text
    return token in words or _singular(token) in words or token in raw_text


def _score(sig: DomainSignature, table_words: set[str], col_words: set[str],
           raw_tables: str, raw_cols: str, present_concepts: set[ConceptRole]) -> tuple[float, list[str]]:
    score = 0.0
    signals: list[str] = []
    matched_tables = [t for t in sig.table_tokens if _token_present(t, table_words, raw_tables)]
    matched_cols = [c for c in sig.column_tokens if _token_present(c, col_words, raw_cols)]
    matched_distinct = [t for t in sig.distinctive_tokens
                        if _token_present(t, table_words, raw_tables)
                        or _token_present(t, col_words, raw_cols)]
    score += _TABLE_HIT * len(matched_tables)
    score += _COLUMN_HIT * len(matched_cols)
    score += _DISTINCTIVE_BONUS * len(matched_distinct)
    matched_concepts = [c for c in sig.kpi_concepts if c in present_concepts]
    score += _CONCEPT_BONUS * len(matched_concepts)
    if matched_distinct:
        signals.append(f"distinctive: {', '.join(sorted(set(matched_distinct))[:4])}")
    if matched_tables:
        signals.append(f"tables: {', '.join(sorted(set(matched_tables))[:5])}")
    if matched_cols:
        signals.append(f"columns: {', '.join(sorted(set(matched_cols))[:5])}")
    return score, signals


def detect_domain(model: SemanticModel, annotations: list[ColumnAnnotation]) -> DomainProfile:
    table_words, col_words = _tokens(model)
    raw_tables = " " + " ".join(_norm(e.table) for e in model.entities) + " "
    raw_cols = " " + " ".join(
        _norm(m.ref.column if m.ref else m.name)
        for e in model.entities for m in e.measures) + " " + " ".join(
        _norm(d.ref.column) for e in model.entities for d in e.dimensions) + " "
    present_concepts = {a.concept for a in annotations}

    scored: list[tuple[DomainSignature, float, list[str]]] = []
    for sig in SIGNATURES:
        s, signals = _score(sig, table_words, col_words, raw_tables, raw_cols, present_concepts)
        scored.append((sig, s, signals))
    scored.sort(key=lambda x: x[1], reverse=True)

    best, best_score, best_signals = scored[0]
    confidence = min(best_score / _SATURATION, 1.0)
    # Disambiguation: if the runner-up is within 15% and shares the winner's score, prefer
    # the one with distinctive-token evidence (already weighted, so usually a no-op).
    runner = scored[1] if len(scored) > 1 else None

    if best_score < 2.0 or confidence < _MIN_CONFIDENCE:
        # Not enough evidence — stay generic so nothing downstream is misled.
        chosen = GENERIC
        return DomainProfile(
            domain=chosen.domain, label=chosen.label, confidence=round(confidence, 2),
            signals=[f"insufficient domain evidence (best='{best.domain}' score {best_score:.1f})"],
            kpi_concepts=[c.value for c in chosen.kpi_concepts],
            actor_terms=list(chosen.actor_terms), subject_singular=chosen.subject_singular,
            subject_plural=chosen.subject_plural, metric_noun=chosen.metric_noun,
            annotations=annotations,
            alternatives=[(s.domain, sc) for s, sc, _ in scored[:4]])

    return DomainProfile(
        domain=best.domain, label=best.label, confidence=round(confidence, 2),
        signals=best_signals, kpi_concepts=[c.value for c in best.kpi_concepts],
        actor_terms=list(best.actor_terms), subject_singular=best.subject_singular,
        subject_plural=best.subject_plural, metric_noun=best.metric_noun,
        annotations=annotations,
        alternatives=[(s.domain, sc) for s, sc, _ in scored[1:4] if sc > 0])
