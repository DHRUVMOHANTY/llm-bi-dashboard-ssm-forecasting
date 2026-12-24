"""
Analyst voice — turn a structured change into a sentence a human analyst would actually write.

This replaces robotic templates like "X moved +17.3% across the analysed period." with grounded,
varied prose: magnitude-aware verbs (edged / rose / climbed / surged), honest qualifiers drawn
ONLY from data we have (rank, severity, magnitude), and never a fabricated cause.

Why deterministic, not an LLM prompt?
  * The configured generation model is flan-t5-base, which reliably follows only `summarize:` and
    ignores freeform "write like a CFO" instructions — a voice contract to it is a no-op.
  * Most of the visible prose is template-generated, not model output, so the lever is the template.
  * Determinism means zero hallucination risk: the number stays canonical, the fact gate still holds.

Model-agnostic by design: `VoiceWriter` is a protocol. `DeterministicVoiceWriter` (the default) is a
crafted human voice with no model. A capable model (Claude/GPT — NOT flan-t5-base) can implement the
SAME protocol later and slot in behind the existing fact gate, with the canonical number passed in so
it can only rephrase, never re-measure.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Change:
    """A canonical, already-computed movement. The voice layer NEVER computes — it only phrases."""
    metric: str
    pct: float | None          # signed percent; None = no reliable change
    rank: int | None = None    # 0 = the most important finding in the set (grounds "the sharpest move")
    severity: str | None = None  # "positive" | "negative" | "warning" | "info"
    timeframe: str | None = None  # e.g. "this year", "over the period" — a real label, never invented


# Magnitude-aware verbs. The verb carries the size of the move so the sentence doesn't have to.
_UP = {"tiny": "edged up", "small": "rose", "mid": "climbed", "big": "surged"}
_DOWN = {"tiny": "edged down", "small": "slipped", "mid": "fell", "big": "dropped"}


def _bucket(pct: float) -> str:
    a = abs(pct)
    if a < 3:
        return "tiny"
    if a < 10:
        return "small"
    if a < 25:
        return "mid"
    return "big"


class VoiceWriter(Protocol):
    """The seam a capable LLM can implement later. Both methods get a canonical Change and may
    only REPHRASE it — the number is authoritative and must survive verbatim."""
    def headline(self, c: Change) -> str: ...
    def sentence(self, c: Change) -> str: ...


class DeterministicVoiceWriter:
    """The default human voice — no model, no hallucination, instant."""

    def headline(self, c: Change) -> str:
        """A short slide/card title: 'Active Customers up 17.3%'."""
        if c.pct is None:
            return c.metric
        dir_word = "up" if c.pct >= 0 else "down"
        return f"{c.metric} {dir_word} {abs(c.pct):.1f}%"

    def sentence(self, c: Change) -> str:
        """A full analyst sentence with a grounded, non-fabricated qualifier."""
        if c.pct is None:
            return f"{c.metric} held broadly flat over the period."
        verb = (_UP if c.pct >= 0 else _DOWN)[_bucket(c.pct)]
        when = f" {c.timeframe}" if c.timeframe else ""
        base = f"{c.metric} {verb} {abs(c.pct):.1f}%{when}"
        return base + _qualifier(c) + "."


def _qualifier(c: Change) -> str:
    """A clause the data ACTUALLY supports — rank, magnitude, severity. No invented causality.

    A "dominates the set" claim requires rank: two findings can't both dominate. So the heroic
    qualifier is reserved for rank 0; everything else leans on the magnitude verb alone (a 27%
    'surged' already reads big without a clause that would repeat across every large mover)."""
    a = abs(c.pct or 0)
    if c.rank == 0 and a >= 25:
        return ", the outsized swing that dominates the set"
    if c.rank == 0 and a >= 10:
        return " — the sharpest move in the set" if c.pct and c.pct < 0 else " — the clearest tailwind in the set"
    if a < 3:
        return ", a marginal shift"
    if (c.severity or "") in ("negative", "warning") and a >= 10:
        return ", a drag worth watching"
    return ""


# The module-level default every caller uses unless a writer is injected.
default_voice: VoiceWriter = DeterministicVoiceWriter()


def headline(c: Change, writer: VoiceWriter | None = None) -> str:
    return (writer or default_voice).headline(c)


def sentence(c: Change, writer: VoiceWriter | None = None) -> str:
    return (writer or default_voice).sentence(c)
