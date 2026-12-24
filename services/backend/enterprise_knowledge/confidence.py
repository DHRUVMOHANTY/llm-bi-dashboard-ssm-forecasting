"""
Confidence model (Phase 48B, deterministic — no LLM).

Every concept mapping carries an auditable confidence built from the retrieval method, the
resolved domain's own confidence (don't trust a concept more than the domain it came from),
whether the schema's structural role agrees with the concept's entity type, and a mild
importance prior. ``TAU_HIGH`` is the gate: at or above it a mapping is *resolved* and may reach
the parser; below it the column stays UNRESOLVED and the structural pipeline handles it as today.
"""

from __future__ import annotations

# Gate: at/above → resolved; below → UNRESOLVED (safe, no downstream change).
TAU_HIGH = 0.75
# Embedding fallback only PROPOSES at/above this cosine (Phase 53: calibrated for alias-level
# MiniLM, whose genuine-synonym cosines sit ~0.6-0.85 while unrelated columns stay ≤~0.4 — the
# separation measured during calibration). Precision-first: below this the column stays UNRESOLVED.
TAU_EMBED = 0.55
# Phase 53 embedding calibration band. Raw alias-level cosine is mapped onto a confidence base so
# a genuine semantic match (cosine ≥ ~0.62) can clear TAU_HIGH while an unrelated one cannot. This
# calibrates ONLY the embedding branch; the alias (=1.0) and token bases are unchanged.
_EMB_FLOOR, _EMB_CEIL = 0.45, 0.78


def method_base(method: str, raw: float) -> float:
    """Base score before context factors. ``raw`` is overlap (token) or cosine (embedding)."""
    if method == "alias":
        return 1.0
    if method == "token":
        return 0.6 + 0.3 * max(0.0, min(raw, 1.0))   # strong overlap ≈ 0.9
    if method == "embedding":
        # Calibrated rescale of the alias-level cosine → [0.6, 1.0].
        x = (raw - _EMB_FLOOR) / (_EMB_CEIL - _EMB_FLOOR)
        return 0.6 + 0.4 * max(0.0, min(1.0, x))
    return 0.0


def compose(*, method: str, raw: float, domain_confidence: float,
            structural_agreement: bool, importance: float) -> float:
    """Final confidence ∈ [0,1].

    The domain factor encodes "don't trust a concept more than its domain" — but an EXACT
    alias is itself strong domain evidence (the business term appeared verbatim), so it gets a
    high floor and barely depends on domain confidence. Token/embedding matches stay fully
    domain-sensitive, since they're weaker evidence that the right pack was even chosen.
    """
    dc = max(0.0, min(domain_confidence, 1.0))
    base = method_base(method, raw)
    domain_factor = (0.85 + 0.15 * dc) if method == "alias" else (0.6 + 0.4 * dc)
    agree_factor = 1.0 if structural_agreement else 0.5
    importance_factor = 0.9 + 0.1 * max(0.0, min(importance, 1.0))
    return round(base * domain_factor * agree_factor * importance_factor, 4)
