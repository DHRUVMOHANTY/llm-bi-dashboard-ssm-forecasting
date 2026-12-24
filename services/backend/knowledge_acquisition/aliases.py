"""
Alias Discovery (Phase 50, Part 4).

Deterministically generate *candidate* aliases for a column/concept name from its morphology —
snake_case / camelCase splits, joined forms, naive pluralisation, and a small fixed table of
business abbreviations. These are suggestions only; every alias is reviewed and validated before
anything is published. No AI, no fuzzy matching.
"""

from __future__ import annotations

import re

_CAMEL = re.compile(r"([a-z0-9])([A-Z])")
_SEP = re.compile(r"[\s_\-./]+")

# Bidirectional business abbreviations (expanded ⇆ short). Applied deterministically.
_ABBREV = {
    "qty": "quantity", "amt": "amount", "rev": "revenue", "avg": "average", "pct": "percent",
    "yr": "year", "mo": "month", "dt": "date", "num": "number", "cnt": "count", "vol": "volume",
    "cust": "customer", "prod": "product", "inv": "inventory", "txn": "transaction",
    "dept": "department", "mfg": "manufacturing", "wh": "warehouse", "gm": "gross margin",
}
_EXPAND = dict(_ABBREV)
_CONTRACT = {v: k for k, v in _ABBREV.items()}


def _spaced(name: str) -> str:
    return _SEP.sub(" ", _CAMEL.sub(r"\1 \2", name)).strip().lower()


def generate_aliases(name: str, *, extra: list[str] | None = None) -> list[str]:
    """Candidate aliases for ``name``, deterministically ordered, excluding the name itself."""
    spaced = _spaced(name)
    tokens = spaced.split()
    cands: set[str] = set()

    cands.add(spaced)                       # "net sales"
    cands.add(spaced.replace(" ", "_"))     # "net_sales"
    cands.add("".join(tokens))              # "netsales"

    # naive pluralisation / singularisation of the whole phrase
    if spaced.endswith("s"):
        cands.add(spaced[:-1])
    else:
        cands.add(spaced + "s")

    # abbreviation expansion/contraction, token-wise
    expanded = [_EXPAND.get(t, t) for t in tokens]
    contracted = [_CONTRACT.get(t, t) for t in tokens]
    if expanded != tokens:
        cands.add(" ".join(expanded))
    if contracted != tokens:
        cands.add(" ".join(contracted))

    for e in (extra or []):
        cands.add(_spaced(e))

    cands.discard(spaced if name.strip().lower() == spaced else "")
    cands.discard(name.strip().lower())
    return sorted(a for a in cands if a and a != name.strip().lower())
