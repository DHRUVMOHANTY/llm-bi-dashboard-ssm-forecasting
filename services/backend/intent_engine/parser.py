"""
Deterministic communication-intent parser.

Lexicon + light phrase extraction — no model call, instant, unit-testable. Every
matched field traces back to a token in the prompt. Mirrors the synonym-scoring style
already used by the command-palette intent parser and `_match_measure`.

LLM enrichment can later be layered *behind this same schema* (the planner and API only
ever see a validated CommunicationIntent), but planning stays deterministic.
"""
from __future__ import annotations

import re

from .models import CommunicationIntent

# ── Lexicons ──────────────────────────────────────────────────────────────────────
# Each entry: canonical value → trigger keywords. Order matters where ambiguous
# (earlier = higher priority). Multi-word phrases are matched as substrings.

_SURFACE: list[tuple[str, list[str]]] = [
    ("memo", ["memo", "executive summary", "exec summary", "board pack", "report", "one-pager",
              "one pager", "write-up", "write up", "briefing note", "narrative summary"]),
    ("dashboard", ["dashboard", "monitor", "control panel", "ops panel", "live view", "cockpit"]),
    ("presentation", ["presentation", "deck", "slides", "slide", "pitch", "keynote", "story"]),
]

_AUDIENCE: list[tuple[str, list[str]]] = [
    ("investor", ["investor", "vc", "venture", "fundrais", "funding", "raise", "pitch", "shareholder"]),
    ("board", ["board", "boardroom", "directors", "board review", "board pack"]),
    ("finance", ["finance", "financial", "cfo", "controller", "treasury", "fp&a", "fpa", "margin", "profitability"]),
    ("operations", ["operations", "operational", "ops", "supply chain", "logistics", "tactical", "frontline"]),
    ("executive", ["executive", "exec", "c-suite", "csuite", "ceo", "leadership", "management"]),
]

_ARCHETYPE: list[tuple[str, list[str]]] = [
    ("turnaround", ["turnaround", "recovery", "recover", "mixed picture", "comeback", "stabiliz", "stabiliz"]),
    ("risk_alert", ["risk", "threat", "decline", "declining", "concern", "exposure", "anomaly", "anomalies", "alert", "warning", "downturn", "crisis", "churn"]),
    ("opportunity", ["opportunity", "opportunit", "upside", "untapped", "potential", "whitespace", "white space", "expansion opportunity"]),
    ("growth_story", ["growth", "grow", "expansion", "expand", "scale", "scaling", "momentum", "accelerat", "surge", "breakout"]),
    ("steady_state", ["steady", "stable", "stability", "status quo", "baseline", "performance review", "health check", "state of"]),
]

_TONE: list[tuple[str, list[str]]] = [
    ("analytical", ["analytical", "analysis", "deep dive", "deep-dive", "rigorous", "technical", "data-driven", "drill", "granular", "quant"]),
    ("operational", ["operational", "operations", "ops", "tactical", "day-to-day", "frontline"]),
    ("executive", ["executive", "investor", "board", "c-suite", "leadership", "concise", "high-level", "boardroom", "ready"]),
]

_DENSITY: list[tuple[str, list[str]]] = [
    ("minimal", ["compact", "concise", "brief", "short", "minimal", "snapshot", "quick", "one-pager", "one pager", "at a glance", "tl;dr", "summary only"]),
    ("detailed", ["detailed", "comprehensive", "in-depth", "in depth", "thorough", "deep", "full", "exhaustive", "complete picture", "everything"]),
    # medium is the default and needs no triggers.
]

_TIME_FRAMING: list[tuple[str, list[str]]] = [
    ("quarterly", ["quarterly", "quarter", "q1", "q2", "q3", "q4", "qoq"]),
    ("annual", ["annual", "yearly", "fiscal year", "fy", "year-end", "yoy", "full-year"]),
    ("monthly", ["monthly", "month", "mom"]),
    ("weekly", ["weekly", "week", "wow"]),
]

# Domain nouns we recognise as focus areas even without a "focused on" trigger.
_FOCUS_KEYWORDS: list[str] = [
    "profitability", "profit", "margin", "efficiency", "revenue", "sales", "cost", "costs",
    "expense", "expenses", "growth", "retention", "churn", "acquisition", "conversion",
    "supply chain", "inventory", "logistics", "forecasting", "forecast", "anomaly", "anomalies",
    "risk", "pricing", "demand", "utilization", "utilisation", "productivity", "cash flow",
    "cashflow", "expansion", "performance", "quality", "throughput", "capacity",
    # geographies / segments
    "apac", "emea", "americas", "europe", "asia", "north america", "latam", "region", "regions",
    "category", "categories", "segment", "segments", "product", "products", "channel", "channels",
]

# Phrases after which the remainder of the clause is a focus statement.
_FOCUS_TRIGGERS = [
    "focused on", "focusing on", "focus on", "centered on", "centred on", "centered around",
    "about", "highlighting", "emphasizing", "emphasising", "around", "covering", "on the topic of",
]

_STOPWORDS = {"the", "a", "an", "and", "or", "with", "for", "of", "to", "our", "their", "its", "in", "on"}


def _kw_match(text: str, kw: str) -> bool:
    """Word-START boundary match: 'board' hits "board review" but NOT "dashboard",
    while stem prefixes still work ('accelerat' → "accelerating", 'fundrais' →
    "fundraising"). Substring-from-word-start, not whole-word, by design."""
    return re.search(r"\b" + re.escape(kw), text) is not None


def _find(text: str, lexicon: list[tuple[str, list[str]]]) -> tuple[str | None, str | None]:
    """Return (canonical, matched_keyword) for the first lexicon entry that hits."""
    for canonical, keywords in lexicon:
        for kw in keywords:
            if _kw_match(text, kw):
                return canonical, kw
    return None, None


def _extract_focus(text: str) -> list[str]:
    """Pull focus terms from (a) text after a focus trigger phrase and (b) any known
    domain keyword anywhere in the prompt. De-duplicated, order-preserving."""
    found: list[str] = []

    def _add(term: str) -> None:
        t = term.strip().strip(".,;:")
        if t and t not in found:
            found.append(t)

    # (a) trigger-phrase clauses → split on conjunctions/commas
    for trig in _FOCUS_TRIGGERS:
        idx = text.find(trig)
        while idx != -1:
            tail = text[idx + len(trig):]
            # Stop the clause at a hard boundary.
            clause = re.split(r"[.;]| (?:and then|then|so that|in order)", tail, maxsplit=1)[0]
            for part in re.split(r",|\band\b|&|/", clause):
                words = [w for w in re.findall(r"[a-z0-9\- ]+", part)]
                phrase = " ".join(words).strip()
                phrase = " ".join(w for w in phrase.split() if w not in _STOPWORDS).strip()
                # Keep short, noun-like phrases only (avoid swallowing the whole sentence).
                if phrase and len(phrase.split()) <= 4:
                    _add(phrase)
            idx = text.find(trig, idx + len(trig))

    # (b) known domain keywords anywhere (word-start boundary, so "cost" ≠ "customer")
    for kw in _FOCUS_KEYWORDS:
        if _kw_match(text, kw):
            _add(kw)

    # Clean the chip set: prefer crisp single concepts.
    #  1. drop a single-word stem that's a prefix-fragment of a longer single word
    #     ("profit" → kept as "profitability")
    #  2. drop a run-on phrase whose every word is already captured on its own
    #     ("profitability efficiency" → dropped; "profitability" + "efficiency" remain)
    singles = {t for t in found if " " not in t}
    out: list[str] = []
    for t in found:
        if " " not in t and any(t != o and " " not in o and t in o for o in found):
            continue
        if " " in t and all(w in singles for w in t.split()):
            continue
        out.append(t)
    return out[:8]


def parse_communication_intent(prompt: str) -> CommunicationIntent:
    """Deterministically read a generation prompt into a CommunicationIntent.

    Defaults stand in for un-signalled dimensions; `matched` records the trigger
    token for every non-default field; `confidence` is the share of the 6 primary
    dimensions the prompt explicitly signalled."""
    raw = prompt or ""
    text = raw.lower()
    matched: dict[str, str] = {}

    intent = CommunicationIntent(raw_prompt=raw.strip())

    surface, kw = _find(text, _SURFACE)
    if surface:
        intent.surface = surface
        matched["surface"] = kw  # type: ignore[assignment]

    audience, kw = _find(text, _AUDIENCE)
    if audience:
        intent.audience = audience
        matched["audience"] = kw  # type: ignore[assignment]

    archetype, kw = _find(text, _ARCHETYPE)
    if archetype:
        intent.archetype = archetype
        matched["archetype"] = kw  # type: ignore[assignment]

    tone, kw = _find(text, _TONE)
    if tone:
        intent.tone = tone
        matched["tone"] = kw  # type: ignore[assignment]

    density, kw = _find(text, _DENSITY)
    if density:
        intent.density = density
        matched["density"] = kw  # type: ignore[assignment]

    framing, kw = _find(text, _TIME_FRAMING)
    if framing:
        intent.time_framing = framing
        matched["time_framing"] = kw  # type: ignore[assignment]

    # Risk vs growth lean — independent of the archetype id, used by the planner for
    # storytelling intensity and focus weighting.
    if any(_kw_match(text, w) for w in ["risk", "decline", "threat", "anomaly", "concern", "downturn", "churn"]):
        intent.risk_growth = "risk"
        matched.setdefault("risk_growth", "risk")
    elif any(_kw_match(text, w) for w in ["growth", "expansion", "scale", "momentum", "upside", "accelerat"]):
        intent.risk_growth = "growth"
        matched.setdefault("risk_growth", "growth")

    intent.focus = _extract_focus(text)
    if intent.focus:
        matched["focus"] = ", ".join(intent.focus)

    # Audience implies a tone when none was stated explicitly.
    if "tone" not in matched:
        if intent.audience in ("investor", "board", "finance", "executive"):
            intent.tone = "executive"
        elif intent.audience == "operations":
            intent.tone = "operational"

    # Confidence: how many of the 6 primary dimensions were explicitly signalled.
    primary = ["surface", "audience", "archetype", "tone", "density", "focus"]
    intent.confidence = round(sum(1 for k in primary if k in matched) / len(primary), 2)
    intent.matched = matched
    return intent
