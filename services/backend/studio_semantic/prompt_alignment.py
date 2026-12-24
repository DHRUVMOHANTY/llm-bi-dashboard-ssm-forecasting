"""
v1.2 Task 5 — Prompt vs Dataset Validation.

Found live: a prompt naming a business concept absent from the dataset (e.g. "Show me a
revenue dashboard" against an HR dataset with no revenue measure) resolves ``focus.measures``
to an empty list and silently falls through to whatever the dataset actually supports — no
message is ever shown. The user has no way to tell "the system understood revenue and it
isn't here" from "the system didn't understand the prompt at all".

This module answers that question deterministically, reusing the same synonym vocabulary the
resolver itself uses (``communication_planner.planner._FOCUS_SYNONYMS``) — no new hardcoded
domain list, no LLM.
"""
from __future__ import annotations

import re

# These canonical keys describe DIMENSIONS, not measures — checking them against measure names
# would misfire (a dataset can have a "region" dimension with no measure literally named region).
_DIMENSION_KEYS = {"region", "category", "channel", "supply chain"}


def _prompt_has_term(low_prompt: str, canonical: str, synonyms: list[str]) -> bool:
    for word in (canonical, *synonyms):
        if f" {word} " in low_prompt or low_prompt.strip().startswith(word):
            return True
    return False


def validate_prompt_alignment(prompt: str, measure_names: list[str]) -> dict | None:
    """None when the prompt's business vocabulary (if any) is present in this dataset's
    measures. Otherwise a notice: which business concept(s) the prompt named that this dataset
    does not have a measure for, and what the dataset offers instead.

    Takes a plain measure-name list (not a ``SemanticModel``) so it works from either
    generation pipeline — the conversational Studio session (``SemanticModel.all_measures()``)
    and the direct ``/api/studio/generate`` endpoint (``semantic_parser`` column profiles)."""
    from communication_planner.planner import _FOCUS_SYNONYMS

    low = f" {prompt.lower()} "
    measure_words: set[str] = set()
    for name in measure_names:
        measure_words.update(w for w in re.findall(r"[a-z]+", name.lower()) if len(w) > 2)

    missing: list[str] = []
    for canonical, synonyms in _FOCUS_SYNONYMS.items():
        if canonical in _DIMENSION_KEYS:
            continue
        if not _prompt_has_term(low, canonical, synonyms):
            continue
        candidates = {canonical, *synonyms}
        if candidates & measure_words:
            continue  # the concept (or a synonym of it) IS present as a measure — fine
        missing.append(canonical)

    if not missing:
        return None

    detected = measure_names[:8]
    terms = sorted(set(missing))
    return {
        "requestedTerms": terms,
        "detectedKpis": detected,
        "message": (
            f"{', '.join(t.title() for t in terms)} metrics were not detected in this dataset. "
            f"Generating a dashboard from the KPIs that are available instead: "
            f"{', '.join(detected) if detected else 'none identified'}."
        ),
    }
