"""
Offline Knowledge Embedding Index (Phase 53).

Embeds ONLY enterprise knowledge — never datasets. Per pack, the concept texts
(``name . meaning aliases: …``) are embedded once and the vectors are cached to disk, keyed on
``(model_id, pack content checksum)``. The index therefore rebuilds ONLY when a knowledge pack
changes (its concept text/checksum changes) — not when a dataset is analysed.

  • :func:`load_or_build`  — return (concept_ids, vectors) for a pack, from cache or by embedding.
  • :func:`build_all`      — (re)build the whole tree's index offline (the CLI below).
  • :func:`index_status`   — what's cached vs stale, for the performance/ops report.

Deterministic, offline, numpy-only at rest (an ``.npz`` per pack + a ``.json`` manifest). No vector
database, no FAISS — a tiny per-pack matrix is all cosine retrieval needs. Fail-soft: any I/O or
model error falls back to in-memory embedding (or, with no provider, to the dormant lexical path).
"""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path

from .loader import KnowledgePack, knowledge_root

_log = logging.getLogger(__name__)


def _cache_dir() -> Path:
    return knowledge_root() / "_embeddings"


def _safe(key: str) -> str:
    return key.replace("/", "__")


def _model_tag(model_id: str | None) -> str:
    return hashlib.sha1((model_id or "none").encode("utf-8")).hexdigest()[:8]


def _paths(pack_key: str, model_id: str | None) -> tuple[Path, Path]:
    """Cache file paths, tagged by model so different models never overwrite each other."""
    stem = f"{_safe(pack_key)}.{_model_tag(model_id)}"
    d = _cache_dir()
    return d / f"{stem}.npz", d / f"{stem}.json"


def surface_forms(pack: KnowledgePack) -> tuple[list[str], list[str]]:
    """The (forms, owner_ids) that get embedded — one row PER SURFACE FORM (concept name + each
    alias, normalized). Alias-level (short) embedding matches a short column name far better than
    a long concept passage, and retrieval max-pools these per concept. The owner list maps each
    embedded form back to its concept id."""
    from .index import norm
    forms: list[str] = []
    owner: list[str] = []
    for cid, c in pack.concepts.items():
        seen: set[str] = set()
        for surface in (c.name, *c.aliases):
            f = norm(surface)
            if f and f not in seen:
                seen.add(f)
                forms.append(f)
                owner.append(cid)
    return forms, owner


def checksum(model_id: str | None, forms: list[str], owner: list[str]) -> str:
    """Content hash over the model id + every (owner, form) — changes iff the pack surface forms
    (or the model) change, which is exactly when the index must rebuild."""
    h = hashlib.sha256()
    h.update((model_id or "none").encode("utf-8"))
    for o, f in zip(owner, forms):
        h.update(b"\x00"); h.update(o.encode("utf-8"))
        h.update(b"\x01"); h.update(f.encode("utf-8"))
    return h.hexdigest()


def load_or_build(pack: KnowledgePack, provider, *, write: bool = True):
    """Return ``(forms, vectors, owner_ids)`` for the pack (one vector per surface form), or
    ``None`` when no provider/model is available. Uses the disk cache when the checksum matches;
    otherwise embeds and (optionally) writes the cache."""
    if provider is None or not getattr(provider, "available", False):
        return None
    forms, owner = surface_forms(pack)
    if not forms:
        return None
    ck = checksum(provider.model_id, forms, owner)
    npz, man = _paths(pack.key, provider.model_id)

    if npz.is_file() and man.is_file():
        try:
            meta = json.loads(man.read_text(encoding="utf-8"))
            if meta.get("checksum") == ck:
                import numpy as np
                data = np.load(npz, allow_pickle=False)
                return list(meta["forms"]), data["vectors"], list(meta["owner"])
        except Exception as e:
            _log.debug("EKL index cache miss for %s (%s) — rebuilding", pack.key, e)

    vecs = provider.embed(forms)
    if vecs is None:
        return None
    import numpy as np
    vecs = np.asarray(vecs, dtype="float32")
    if write:
        try:
            _cache_dir().mkdir(parents=True, exist_ok=True)
            np.savez_compressed(npz, vectors=vecs)
            man.write_text(json.dumps({
                "pack": pack.key, "model_id": provider.model_id, "checksum": ck,
                "forms": forms, "owner": owner,
                "dims": int(vecs.shape[1]), "count": int(vecs.shape[0]),
                "concepts": len(pack.concepts),
            }, indent=2) + "\n", encoding="utf-8")
        except Exception as e:
            _log.warning("EKL index cache write failed for %s: %s", pack.key, e)
    return forms, vecs, owner


def build_all(store=None, provider=None) -> list[dict]:
    """(Re)build the embedding index for every served pack. The offline build step."""
    from .embedding import default_provider
    from .loader import get_store
    store = store or get_store()
    provider = provider or default_provider()
    rows: list[dict] = []
    for p in store.all_packs():
        r = load_or_build(p, provider, write=True)
        rows.append({"pack": p.key, "concepts": len(p.concepts),
                     "built": r is not None,
                     "dims": (int(r[1].shape[1]) if r is not None else None),
                     "model": getattr(provider, "model_id", None)})
    return rows


def index_status(store=None, provider=None) -> dict:
    """Report cached vs stale per pack (for the performance/ops report)."""
    from .embedding import default_provider
    from .loader import get_store
    store = store or get_store()
    provider = provider or default_provider()
    available = bool(getattr(provider, "available", False))
    packs = []
    for p in store.all_packs():
        forms, owner = surface_forms(p)
        mid = getattr(provider, "model_id", None)
        ck = checksum(mid, forms, owner) if available else None
        _, man = _paths(p.key, mid)
        cached = fresh = False
        if man.is_file():
            try:
                meta = json.loads(man.read_text(encoding="utf-8"))
                cached = True
                fresh = meta.get("checksum") == ck
            except Exception:
                pass
        packs.append({"pack": p.key, "cached": cached, "fresh": fresh, "concepts": len(p.concepts)})
    return {"provider_available": available,
            "model_id": getattr(provider, "model_id", None),
            "cache_dir": str(_cache_dir()), "packs": packs}


def main(argv: list[str] | None = None) -> int:  # pragma: no cover
    import sys
    argv = argv if argv is not None else sys.argv[1:]
    cmd = argv[0] if argv else "build"
    if cmd == "build":
        for row in build_all():
            print(row)
        return 0
    if cmd == "status":
        print(json.dumps(index_status(), indent=2))
        return 0
    print("usage: python -m enterprise_knowledge.embedding_index [build|status]")
    return 2


if __name__ == "__main__":  # pragma: no cover
    import sys
    sys.exit(main())
