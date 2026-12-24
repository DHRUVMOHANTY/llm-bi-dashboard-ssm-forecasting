"""
Phase 45C — the Claude-backed Executive Voice (DORMANT until a key is present).

This is the path that makes the narration genuinely feel like a person wrote it. It implements the
SAME narrate() contract as the deterministic ExecutiveVoice and slots in behind a strict FACT GATE:

  * It is given ONLY governed prose + the canonical numbers; it may rephrase, never re-measure.
  * Its output is rejected (→ deterministic fallback) if it introduces ANY number not already in
    the governed input, if it drops below a sanity length, or if it fails the quality gate.
  * It is OFF unless ANTHROPIC_API_KEY is set. No key → available() is False → callers use the
    deterministic voice. There is no behavioural change to the shipped product until a key is added.

Nothing here calls the network at import time. The `anthropic` package is imported lazily so the
backend has no new hard dependency.
"""
from __future__ import annotations

import os
import re

from .models import NarrationContext
from .quality import _NUM, passes

_MODEL = os.environ.get("NARRATOR_MODEL", "claude-opus-4-8")
_SYSTEM = (
    "You are a seasoned executive analyst explaining a business to its leadership, in conversation. "
    "You will be given GOVERNED findings (already computed and verified). Rephrase them so they read "
    "like a sharp human analyst talking — calm, natural, never dramatic, never marketing copy. "
    "Hard rules: never invent a fact, cause, number, or recommendation; never change a number; never "
    "contradict the findings; introduce exactly one new idea per paragraph; do not repeat the headline "
    "or name the same metric in every sentence; avoid BI clichés ('the data shows', 'overall', "
    "'across the analysed period'). Explain — never decide."
)


def available() -> bool:
    """True only when a key is configured AND the SDK is importable. Dormant otherwise."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return False
    try:
        import anthropic  # noqa: F401
    except Exception:
        return False
    return True


def _governed_numbers(paragraphs: list[tuple[str, str]]) -> set[str]:
    nums: set[str] = set()
    for text, _ in paragraphs:
        for n in _NUM.findall(text or ""):
            nums.add(n.rstrip("%").replace(",", ""))
    return nums


def _fact_gate(output: str, governed_nums: set[str]) -> bool:
    """Reject if the model introduced a number the governed input did not contain. This is the
    anti-hallucination contract: the voice may drop numbers, never add one."""
    for n in _NUM.findall(output or ""):
        norm = n.rstrip("%").replace(",", "")
        if norm and norm not in governed_nums:
            # Allow trivial ordinals the model might use ('one region', 'first') — those are words,
            # not digits, so they won't appear here. A real digit not in the input fails the gate.
            return False
    return True


class ClaudeVoice:
    """A frontier-model narrator behind the fact gate. Implements the ExecutiveVoice contract."""

    def narrate(self, paragraphs: list[tuple[str, str]], ctx: NarrationContext) -> list[str] | None:
        """Return rephrased paragraphs, or None to signal the caller to fall back. Never raises into
        the generation path."""
        if not available():
            return None
        try:
            import anthropic
            client = anthropic.Anthropic()
            governed = "\n".join(f"- ({pol}) {txt}" for txt, pol in paragraphs if txt)
            limits = {"dashboard": "Write at most 2 short paragraphs, 40–60 words total, punchy.",
                      "presentation": "Write one tight sentence per finding, no paragraphs.",
                      "memo": "Write 300–500 words: build context, connect evidence, explain implications."}
            instruction = limits.get(ctx.surface, limits["memo"])
            avoid = f" Do not restate this headline: \"{ctx.headline}\"." if ctx.headline else ""
            msg = client.messages.create(
                model=_MODEL, max_tokens=1200, system=_SYSTEM,
                messages=[{"role": "user", "content": (
                    f"{instruction}{avoid}\n\nGOVERNED FINDINGS (rephrase only):\n{governed}")}],
            )
            text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()
        except Exception:
            return None

        if not text or len(text) < 20:
            return None
        if not _fact_gate(text, _governed_numbers(paragraphs)):
            return None
        if not passes(text, headline=ctx.headline, kpi_names=ctx.kpi_names, min_score=70.0):
            return None
        paras = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
        return paras or [text]
