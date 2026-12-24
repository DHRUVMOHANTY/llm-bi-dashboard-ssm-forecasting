"""
Dimension quality scoring (Phase 22, slice 3).

A graded 0–1 score for how good a dimension is to slice a metric by. Promotes the
slice-bys an analyst reaches for (date, geography, category, product, customer, segment,
channel); penalizes free-text / person attributes that make meaningless breakdowns
(descriptions, notes, comments, courtesy/job titles, contacts, addresses, emails) and
high-cardinality keys.

Scores on the **physical column** (``dim.ref.column``), not the entity-qualified display
name — otherwise an entity prefix like "Customer Contact Title" would inherit "customer"'s
promotion and mask the "contact" penalty. Operates on the SemanticModel ``Dimension``
(kind / cardinality / column) — no connector specifics. Deterministic.
"""

from __future__ import annotations

import re

from semantic_model.models import Dimension

# Strong business slice-bys (a real analytical breakdown axis).
_STRONG_PROMOTE = (
    "category", "subcategory", "product", "brand", "region", "country", "state",
    "province", "city", "territory", "continent", "segment", "channel", "department",
    "store", "market", "industry", "supplier", "vendor", "customer", "account",
)
# Weaker but still legitimate categorical axes.
_WEAK_PROMOTE = ("type", "status", "tier", "plan", "method", "source", "campaign",
                 "group", "class", "mode", "stage", "priority")
# Free-text / identity / person attributes — poor or nonsensical breakdowns.
_STRONG_PENALIZE = (
    "description", "desc", "note", "comment", "remark", "memo", "courtesy",
    "salutation", "address", "street", "email", "phone", "fax", "url", "website",
    "homepage", "contact", "summary", "text", "message", "photo", "picture", "password",
)
# Mildly penalized (a label column is OK when paired with a strong-promote entity).
_WEAK_PENALIZE = ("name", "fullname", "firstname", "lastname", "title", "label")

_HIGH_CARDINALITY = 50


def _norm(name: str) -> str:
    s = re.sub(r"[_\-]+", " ", name)
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)
    return s.lower().strip()


def _has(text: str, tokens) -> bool:
    return any(re.search(rf"(^|[^a-z]){re.escape(t)}([^a-z]|$)", text) for t in tokens)


def score_dimension(dim: Dimension) -> float:
    """0 (useless) … 1 (excellent slice-by). Combines kind, column semantics, cardinality."""
    # Score the physical column, not the entity-qualified name (avoids prefix leakage).
    text = _norm(dim.ref.column if dim.ref else dim.name)

    score = 0.5
    if dim.kind == "geographic":
        score += 0.30
    elif dim.kind == "categorical":
        score += 0.15
    elif dim.kind == "descriptive":
        score -= 0.40
    elif dim.kind == "identifier":
        score -= 0.50

    if _has(text, _STRONG_PROMOTE):
        score += 0.30
    elif _has(text, _WEAK_PROMOTE):
        score += 0.15
    if _has(text, _STRONG_PENALIZE):
        score -= 0.50
    elif _has(text, _WEAK_PENALIZE):
        score -= 0.25

    if dim.is_high_cardinality:
        score -= 0.30
    card = dim.cardinality
    if card is not None:
        if card <= 1:
            score -= 0.30          # a single value can't differentiate anything
        elif card > _HIGH_CARDINALITY:
            score -= 0.25

    return max(0.0, min(1.0, round(score, 3)))


def score_time_dimension() -> float:
    """A time spine is always an excellent breakdown (trends)."""
    return 0.9
