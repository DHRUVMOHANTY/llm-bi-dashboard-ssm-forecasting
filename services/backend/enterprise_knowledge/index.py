"""
Concept Index (Phase 48B).

Per knowledge pack, builds the structures retrieval needs:

  • ``alias_map``  — normalized full surface form → concept id   (exact, high precision)
  • ``token_map``  — concept id → its normalized token set        (weak token-overlap fallback)
  • ``vectors``    — concept embedding matrix                      (only when a provider is available)

Normalization handles snake_case, camelCase, kebab-case, punctuation and naive singular/plural,
so ``"MonthlyCharges"``, ``"monthly_charges"`` and ``"Monthly Charges"`` collapse to one key.

Under the default :class:`NullEmbeddingProvider` the vector slot is empty and embedding lookups
return ``None`` — the lexical maps still work fully.
"""

from __future__ import annotations

import re

from .embedding import EmbeddingProvider, default_provider
from .models import Concept, KnowledgePack

_CAMEL = re.compile(r"([a-z0-9])([A-Z])")
_SEP = re.compile(r"[\s_\-./]+")
_STOP = {"id", "the", "of", "a", "total", "amount", "no", "num", "code", "key"}


def norm(s: str) -> str:
    """Lowercase, split camelCase, collapse separators → space-delimited token string."""
    s = _CAMEL.sub(r"\1 \2", str(s))
    s = _SEP.sub(" ", s)
    return s.lower().strip()


def _singular(w: str) -> str:
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def tokens(s: str) -> set[str]:
    return {_singular(w) for w in norm(s).split() if w}


def content_tokens(s: str) -> set[str]:
    """Meaningful tokens — stopwords dropped (so 'total_amount' doesn't match everything)."""
    return {t for t in tokens(s) if t not in _STOP}


class ConceptIndex:
    """Lexical (+ optional vector) index over one pack's effective concepts."""

    def __init__(self, pack: KnowledgePack, provider: EmbeddingProvider | None = None):
        self.pack = pack
        self.provider = provider or default_provider()
        self.alias_map: dict[str, str] = {}          # normalized form → concept id
        self.token_sets: dict[str, set[str]] = {}    # concept id → content token set
        self._concept_ids: list[str] = []
        self._vectors = None                          # np.ndarray (surface-form vectors) | None
        self._owner: list[str] = []                   # form index → concept id (alias-level)
        self._build()

    def _build(self) -> None:
        for cid, c in self.pack.concepts.items():
            # alias map: id, name, every alias → this concept
            for surface in (c.id, c.name, *c.aliases):
                self.alias_map.setdefault(norm(surface), cid)
            # token set for weak overlap matching
            toks: set[str] = set()
            for surface in (c.name, *c.aliases):
                toks |= content_tokens(surface)
            self.token_sets[cid] = toks
        # pack-level synonyms: surface form → concept id (override last so they win)
        for surface, cid in self.pack.synonyms.items():
            if cid in self.pack.concepts:
                self.alias_map[norm(surface)] = cid
        self._concept_ids = list(self.pack.concepts.keys())
        self._maybe_build_vectors()

    def _maybe_build_vectors(self) -> None:
        if not self.provider.available or not self._concept_ids:
            return
        # Phase 53: alias-level embeddings from the offline disk cache (embed once, rebuild only
        # when the pack changes). One vector per surface form; retrieval max-pools per concept.
        try:
            from .embedding_index import load_or_build, surface_forms
            built = load_or_build(self.pack, self.provider)
            if built is not None:
                _forms, self._vectors, self._owner = built
                return
            forms, owner = surface_forms(self.pack)   # fail-soft: embed directly, no cache
            self._vectors = self.provider.embed(forms)
            self._owner = owner
        except Exception:
            self._vectors = None

    # ── retrieval primitives ──────────────────────────────────────────────────
    def concept(self, cid: str) -> Concept | None:
        return self.pack.concepts.get(cid)

    def match_exact(self, column: str) -> str | None:
        """Direct alias/synonym hit on the whole (normalized) column name."""
        return self.alias_map.get(norm(column))

    def match_token(self, column: str) -> tuple[str, float] | None:
        """Best concept by content-token overlap. Returns (concept_id, overlap∈0–1).

        Directional ratio (``|inter| / |col|``), unchanged since Phase 48B. NOTE: this method
        also backs column-to-KPI-concept mapping (``mapper.py::_candidates``), whose confidence
        calibration (``confidence.py::method_base``) is tuned to this exact scale — do not swap
        in a different overlap formula here without re-calibrating that composition too. RC1's
        D-01 domain-resolution fix (a column reducing to one generic word spuriously "matching"
        a large, unrelated concept's alias list) is deliberately applied only inside
        ``resolver.py``'s own domain-scoring path (see ``resolver._symmetric_overlap``), which
        does not share this method's calibrated confidence contract.
        """
        col = content_tokens(column)
        if not col:
            return None
        best_id, best = None, 0.0
        for cid, toks in self.token_sets.items():
            if not toks:
                continue
            inter = col & toks
            if not inter:
                continue
            overlap = len(inter) / len(col)
            if overlap > best:
                best, best_id = overlap, cid
        return (best_id, best) if best_id else None

    def _embedding_scores(self, column_text: str):
        """Cosine of the (normalized) query against every surface-form vector, MAX-POOLED per
        concept → (concept_ids, best-sim-per-concept). Returns None when no vectors."""
        if self._vectors is None or not self._owner:
            return None
        import numpy as np
        # Normalize the query the same way surface forms are (camel/snake → spaced), so
        # 'PetroleumDispensed' and 'petroleum_dispensed' embed to the same semantic text.
        q = self.provider.embed([norm(column_text)])
        if q is None:
            return None
        v = self._vectors
        qn = q / (np.linalg.norm(q, axis=1, keepdims=True) + 1e-9)
        vn = v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)
        form_sims = (vn @ qn.T).ravel()               # one score per surface form
        best: dict[str, float] = {}
        for s, cid in zip(form_sims, self._owner):     # max-pool per owning concept
            fs = float(s)
            if cid not in best or fs > best[cid]:
                best[cid] = fs
        ids = list(best.keys())
        return ids, np.asarray([best[c] for c in ids], dtype="float32")

    def match_embedding(self, column_text: str) -> tuple[str, float] | None:
        """Nearest concept by cosine. Returns None when no vectors (the default)."""
        scored = self._embedding_scores(column_text)
        if scored is None:
            return None
        ids, sims = scored
        i = int(sims.argmax())
        return ids[i], float(sims[i])

    def match_embedding_topk(self, column_text: str, k: int = 5) -> list[tuple[str, float]]:
        """Top-K (concept_id, cosine) for explainability — winning + rejected candidates."""
        scored = self._embedding_scores(column_text)
        if scored is None:
            return []
        ids, sims = scored
        order = sims.argsort()[::-1][:k]
        return [(ids[int(j)], float(sims[int(j)])) for j in order]
