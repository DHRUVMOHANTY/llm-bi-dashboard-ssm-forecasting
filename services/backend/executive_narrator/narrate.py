"""
Phase 45C — the Executive Narrator entry point.

ONE function the surfaces call. It owns the voice selection and the safety net:

  1. If the Claude voice is available (key present) AND its output passes the fact + quality gates,
     use it — that's the genuinely human narration.
  2. Otherwise fall back to the deterministic ExecutiveVoice (always available, instant, safe).
  3. Either way, return GOVERNED prose, re-voiced — never a new fact, never a changed number.

The narrator explains governed reasoning. It never creates reasoning.
"""
from __future__ import annotations

from .claude_voice import ClaudeVoice
from .models import NarrationContext
from .voice import ExecutiveVoice

_deterministic = ExecutiveVoice()
_claude = ClaudeVoice()


def narrate(paragraphs: list[tuple[str, str]], ctx: NarrationContext,
            dedupe: bool = True) -> list[str]:
    """Re-voice an ordered list of (governed_text, polarity) into conversational paragraphs.

    `paragraphs` is the governed prose the surface already produced. The return is the same meaning,
    expressed naturally. Deterministic unless a frontier model is wired in and passes the gates.
    `dedupe=False` keeps every governed paragraph (no one-new-thought suppression)."""
    if not paragraphs:
        return []
    # Prefer the frontier voice when it's live and trustworthy; never let it break generation.
    try:
        claude = _claude.narrate(paragraphs, ctx)
    except Exception:
        claude = None
    if claude:
        return claude
    return _deterministic.narrate(paragraphs, ctx, dedupe=dedupe)


def revoice_block(paragraphs: list[str], ctx: NarrationContext, *,
                  polarity: str = "neutral", dedupe: bool = True) -> list[str]:
    """Convenience for surfaces that hold a plain list of governed strings (e.g. memo section
    paragraphs). Polarity defaults to neutral when the surface doesn't track it per-paragraph."""
    return narrate([(p, polarity) for p in paragraphs if p and p.strip()], ctx, dedupe=dedupe)


def revoice_line(text: str, ctx: NarrationContext | None = None) -> str:
    """Re-voice a single standalone governed string (a summary, a slide message)."""
    if not text or not text.strip():
        return text
    out = narrate([(text, "neutral")], ctx or NarrationContext())
    return out[0] if out else text
