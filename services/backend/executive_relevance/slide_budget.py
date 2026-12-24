"""
Phase 36.5.3 — Slide budget enforcement.

Hard caps per deck format. Every surviving slide must introduce at least one new
high-scoring fact; when over budget, drop the lowest-relevance slides first (never the
hero, the decision, or the forecast). Filler and duplicates are removed before the cap.
"""
from __future__ import annotations

BUDGETS = {"briefing": 6, "executive": 8, "board": 10}

# slides that anchor the story and are never dropped by the budget
_PROTECTED_TYPES = {"hero", "decision", "forecast"}


def _protected(slide: dict) -> bool:
    return isinstance(slide, dict) and slide.get("type") in _PROTECTED_TYPES


def enforce_budget(slides: list[dict], deck: str = "executive", *, score_fn=None) -> tuple[list[dict], list[str]]:
    """Return (kept, removed_titles). Keeps protected anchors + the highest-scoring rest,
    in original order, within the budget."""
    budget = BUDGETS.get(deck, 8)
    if len(slides) <= budget:
        return slides, []

    protected = [s for s in slides if _protected(s)]
    rest = [s for s in slides if not _protected(s)]
    remaining = max(0, budget - len(protected))

    ranked = sorted(rest, key=lambda s: (score_fn(s) if score_fn else 0.5), reverse=True)
    keep_rest = set(id(s) for s in ranked[:remaining])
    removed = [str(s.get("title", "")) for s in ranked[remaining:]]

    kept = [s for s in slides if _protected(s) or id(s) in keep_rest]
    return kept, removed
