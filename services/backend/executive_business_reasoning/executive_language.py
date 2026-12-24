"""
Phase 69, Module 12 — Executive Language Rules.

Two small, deterministic checks — a curated banned-phrase list (generic filler the mission names
verbatim: "Metric increased", "build a growth engine") and a naked-percentage detector (a number
followed by "%" with no labelling word — contribution/share/growth/YoY/forecast/confidence/risk/
retention/conversion/margin/variance/mix — anywhere in the surrounding sentence). This is
deliberately NOT a retrofit of the full typed ``fact_registry.labeling.context_label``/``Fact``
system (v2.0's ``PERCENTAGE_VALIDATION_REPORT.md`` scoped that as a larger, separate follow-up); it
is a bounded, additive lint pass any EBRE-produced sentence can be checked against before it
reaches a surface.
"""
from __future__ import annotations

import re

_BANNED_GENERIC = (
    "metric increased", "metric decreased", "build a growth engine", "create growth",
    "drive growth", "improve performance", "increase efficiency",
)

_LABEL_WORDS = (
    "contribution", "share", "growth", "yoy", "qoq", "mom", "year over year", "quarter over quarter",
    "forecast", "confidence", "risk", "retention", "conversion", "margin", "variance", "mix",
    "probability", "attrition", "utilization", "of total", "of revenue", "of sales",
)

_PCT_RE = re.compile(r"(?<!\w)([+\-]?\d+(?:\.\d+)?)\s*%")
_SENTENCE_RE = re.compile(r"[^.!?]*[.!?]|[^.!?]+$")

# Suggested substitutes for vague magnitude language (Module 12) — a lookup for callers building
# sentences, not itself a validation rule.
PREFERRED_TERMS = {
    "largest": "Largest Driver", "biggest": "Biggest Opportunity", "highest_risk": "Highest Risk",
    "fastest": "Fastest Growing Segment", "weakest": "Weakest Performer",
    "bottleneck": "Primary Bottleneck",
}


def find_banned_phrases(text: str) -> list[str]:
    low = (text or "").lower()
    return [p for p in _BANNED_GENERIC if p in low]


def find_unlabeled_percentages(text: str) -> list[str]:
    """Every sentence in ``text`` containing a bare "N%" with no labelling word anywhere in that
    sentence — the mission's own "67%, 57%, 35% mean nothing" complaint, made checkable."""
    offenders = []
    for sentence in _SENTENCE_RE.findall(text or ""):
        if not _PCT_RE.search(sentence):
            continue
        low = sentence.lower()
        if any(w in low for w in _LABEL_WORDS):
            continue
        offenders.append(sentence.strip())
    return offenders


def label_percentage(value: float, context: str) -> str:
    """"{value}% {context}" — the same bounded, direct-labelling fix v2.0 applied at its three
    confirmed offending call sites, offered here as a reusable one-liner."""
    return f"{value:.0f}% {context}".strip()


def lint(text: str) -> dict:
    """{"bannedPhrases": [...], "unlabeledPercentages": [...]} — everything this module flags in
    one call, for a caller (e.g. a QA check) that just wants a pass/fail."""
    return {"bannedPhrases": find_banned_phrases(text),
            "unlabeledPercentages": find_unlabeled_percentages(text)}
