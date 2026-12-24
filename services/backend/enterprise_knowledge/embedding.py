"""
Embedding seam (Phase 48B) — numpy-first, no model dependency yet.

The architecture's retrieval is precision-first: exact alias → normalized token →
*embedding fallback*. Only that last step needs a model. To keep this slice free of any
new image dependency (``sentence-transformers``/``faiss``), the layer ships a
:class:`NullEmbeddingProvider`: it advertises ``available = False`` and returns no vectors,
so the embedding fallback is simply **dormant** — every other (deterministic, lexical) path
works fully, and unknown-only-by-similarity columns stay UNRESOLVED (which is the safe,
designed behaviour).

When ``sentence-transformers`` is approved, a ``MiniLMEmbeddingProvider`` drops in here with
the same interface; nothing else changes. The numpy cosine math already lives in ``index.py``.
"""

from __future__ import annotations

import logging
import os
from typing import Protocol, runtime_checkable

_log = logging.getLogger(__name__)

# The default model when none is configured. NOT hard-coded into the provider logic — it is only
# a fallback for the env var, so the provider stays model-agnostic (swap via EKL_EMBEDDING_MODEL).
_DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


@runtime_checkable
class EmbeddingProvider(Protocol):
    """Embeds short concept/column texts into vectors. ``available`` gates the fallback."""

    @property
    def available(self) -> bool: ...

    @property
    def model_id(self) -> str | None: ...

    def embed(self, texts: list[str]):  # -> "np.ndarray | None"
        ...


class NullEmbeddingProvider:
    """The default. No model, no dependency, no vectors — the embedding fallback is off."""

    @property
    def available(self) -> bool:
        return False

    @property
    def model_id(self) -> str | None:
        return None

    def embed(self, texts: list[str]):
        return None


class RealEmbeddingProvider:
    """Sentence-transformer backed provider (Phase 53). Model-agnostic: the model id comes from
    ``EKL_EMBEDDING_MODEL`` (default all-MiniLM-L6-v2; bge-small-en-v1.5 also recommended). The
    model is loaded ONCE, lazily, and reused. Fail-safe: if sentence-transformers is not installed
    or the model can't load, ``available`` is False and the embedding fallback stays dormant — so
    the deterministic lexical paths still run and nothing regresses.

    Determinism: the model runs on CPU in inference mode (no dropout), so the same text always
    yields the same vector. A bounded per-text query cache makes repeat column embeds instant.
    """

    def __init__(self, model_id: str | None = None, *, cache_size: int = 4096):
        self._model_id = model_id or os.environ.get("EKL_EMBEDDING_MODEL", _DEFAULT_MODEL)
        self._model = None
        self._loaded = False
        self._ok = False
        self._cache: "dict[str, object]" = {}
        self._cache_size = cache_size

    def _load(self):
        if self._loaded:
            return self._model
        self._loaded = True
        try:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self._model_id, device="cpu")
            self._ok = True
            _log.info("EKL embeddings ACTIVE: model=%s dim=%s", self._model_id,
                      getattr(self._model, "get_sentence_embedding_dimension", lambda: "?")())
        except Exception as e:  # missing dep / no model / offline → dormant, never fatal
            self._model = None
            self._ok = False
            _log.warning("EKL RealEmbeddingProvider unavailable (%s): %s", self._model_id, e)
        return self._model

    @property
    def available(self) -> bool:
        self._load()
        return self._ok

    @property
    def model_id(self) -> str | None:
        return self._model_id if self.available else None

    def embed(self, texts: list[str]):
        m = self._load()
        if m is None or not texts:
            return None
        import numpy as np
        texts = [str(t) for t in texts]
        # Single-text (query) path uses the bounded cache — this is the hot retrieval path.
        if len(texts) == 1 and texts[0] in self._cache:
            return self._cache[texts[0]].reshape(1, -1)
        vecs = m.encode(texts, convert_to_numpy=True, normalize_embeddings=False,
                        show_progress_bar=False)
        vecs = np.asarray(vecs, dtype="float32")
        if vecs.ndim == 1:
            vecs = vecs.reshape(1, -1)
        if len(texts) == 1:
            if len(self._cache) >= self._cache_size:
                self._cache.clear()
            self._cache[texts[0]] = vecs[0]
        return vecs


# The process-wide default. Phase 53: activate the real provider when embeddings are enabled AND a
# model is available, else fall back to Null (dormant). Gate: EKL_EMBEDDINGS ∈ {auto|on|off}.
_DEFAULT: "EmbeddingProvider | None" = None


def default_provider() -> EmbeddingProvider:
    global _DEFAULT
    if _DEFAULT is not None:
        return _DEFAULT
    mode = os.environ.get("EKL_EMBEDDINGS", "auto").strip().lower()
    if mode in ("off", "0", "false", "no"):
        _DEFAULT = NullEmbeddingProvider()
    else:
        real = RealEmbeddingProvider()
        _DEFAULT = real if real.available else NullEmbeddingProvider()
    return _DEFAULT


def reset_default_provider() -> None:
    """Drop the cached default provider (tests / after toggling EKL_EMBEDDINGS)."""
    global _DEFAULT
    _DEFAULT = None
