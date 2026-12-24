"""
Phase 36.5.5 — Filler detection.

A slide is filler when it carries no data and exists only to transition or motivate:
section dividers, "What this means", "Not everything is in decline", "The pattern is clear".
These belong as a subtitle on the next real slide, not as a standalone slide.
"""
from __future__ import annotations

import re

# slide types that are inherently data-free transitions
_FILLER_TYPES = {"section", "divider", "transition"}

_FILLER_PHRASES = (
    "what this means", "the pattern is clear", "not everything is in decline",
    "forecast and the actions", "the recovery path", "what is working", "what is failing",
    "these metrics are dragging", "this is the base to build on", "what comes next",
    "let's dive in", "the bottom line",
)

# fields that, if present and non-trivial, mean the slide carries real content
_DATA_FIELDS = ("chart", "computedData", "metric", "value", "kpis", "series", "data",
                "forecast", "table")


def is_filler(slide: dict) -> bool:
    if not isinstance(slide, dict):
        return False
    stype = str(slide.get("type", "")).lower()
    if stype in ("hero", "kpi", "chart", "forecast", "stat", "insight", "decision", "table"):
        # carries data / a first-class purpose — only filler if it's an empty section-like shell
        if stype in ("insight", "decision"):
            pass  # still check phrase/data below
        else:
            return False
    has_data = any(k in slide and slide.get(k) for k in _DATA_FIELDS)
    if has_data:
        return False
    title = str(slide.get("title", "")).lower()
    text = str(slide.get("text", "") or slide.get("subtitle", "")).lower()
    blob = f"{title} {text}"
    if stype in _FILLER_TYPES:
        return True
    if any(p in blob for p in _FILLER_PHRASES) and not has_data:
        return True
    # very short, dataless narrative slide = filler
    if stype in ("narrative", "insight") and len(text.split()) < 14 and not has_data:
        return True
    return False


def filler_subtitle(slide: dict) -> str:
    """The transition line a filler slide contributes as a subtitle elsewhere."""
    return str(slide.get("title", "")).strip()
