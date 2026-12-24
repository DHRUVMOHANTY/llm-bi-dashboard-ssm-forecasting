"""
Phase 61A — Executive elevation.

The Phase 45C voice STRIPS the tells of generated copy (clichés, robotic cadence). This module
adds the other half of an executive register: it LIFTS wording from plain/verbose to concise,
board-level phrasing — without changing a single fact.

Hard safety rules (the same contract as the rest of executive_narrator):
  • NUMBER-SAFE   — every replacement is a whole common English word/phrase; none touch digits,
                    percentages, currency figures, or entity names.
  • MEANING-SAFE  — every mapping is a true synonym or a plain-English simplification. It never
                    adds a claim, a cause, a quantifier, or a direction the source didn't state.
  • POLARITY-SAFE — no mapping turns a neutral statement positive or negative. Direction-bearing
                    upgrades ("went up"→"rose") preserve the direction already present.
  • IDEMPOTENT    — running twice yields the same text (targets are the plain forms, not the
                    executive forms they map to).

What it deliberately does NOT do: invent supporting clauses ("...supported by sustained
performance"). That would be an unsupported statement. Clause-level enrichment is the job of the
dormant Claude voice (behind the fact gate), not the deterministic layer.
"""
from __future__ import annotations

import re

# Verbose / bureaucratic → concise. Classic plain-English executive edits. Longest first so a
# specific phrase wins over a shorter substring. All meaning-identical.
_CONCISION: tuple[tuple[str, str], ...] = (
    ("in spite of the fact that", "although"),
    ("despite the fact that", "although"),
    ("due to the fact that", "because"),
    ("owing to the fact that", "because"),
    ("in the event that", "if"),
    ("for the purpose of", "to"),
    ("with regard to", "regarding"),
    ("with respect to", "regarding"),
    ("in relation to", "regarding"),
    ("a large number of", "many"),
    ("a number of", "several"),
    ("the majority of", "most"),
    ("at this point in time", "currently"),
    ("at the present time", "currently"),
    ("in the near future", "soon"),
    ("in order to", "to"),
    ("has the ability to", "can"),
    ("have the ability to", "can"),
    ("is able to", "can"),
    ("are able to", "can"),
    ("make a decision", "decide"),
    ("take into consideration", "consider"),
    ("in the process of", ""),
    ("a total of", ""),
)

# Weak/casual → executive register. Multi-word or unambiguous whole words only, so there is no
# noun/verb ambiguity (e.g. we never remap the bare word "increase", which can be a noun).
_UPGRADES: tuple[tuple[str, str], ...] = (
    ("went up", "rose"),
    ("went down", "fell"),
    ("goes up", "rises"),
    ("goes down", "falls"),
    ("got bigger", "grew"),
    ("got smaller", "shrank"),
    ("got better", "improved"),
    ("got worse", "deteriorated"),
    # Note: quantity phrases like "a lot of" are count/mass-ambiguous and are deliberately
    # excluded — a context-free swap risks ungrammatical output ("substantial customers").
    ("big jump", "sharp rise"),
    ("big drop", "sharp decline"),
    ("make sure", "ensure"),
    ("find out", "determine"),
    ("look into", "examine"),
    ("keep an eye on", "monitor"),
    ("going forward", "ahead"),
)

_ALL = _CONCISION + _UPGRADES


def _replace_phrase(text: str, needle: str, repl: str) -> str:
    """Case-insensitive, whole-word replacement that preserves surrounding spacing. Word-boundary
    anchored so 'many' inside 'Germany' or a figure is never touched."""
    pattern = re.compile(r"(?<![A-Za-z0-9])" + re.escape(needle) + r"(?![A-Za-z0-9])",
                         flags=re.IGNORECASE)
    if repl == "":
        # Drop the phrase and any comma/space it leaves behind.
        out = pattern.sub("", text)
        out = re.sub(r"\s{2,}", " ", out)
        out = re.sub(r"\s+([.,;:])", r"\1", out)
        return out
    return pattern.sub(repl, text)


def elevate(text: str) -> str:
    """Lift one block of governed prose to an executive register. Number-, entity-, meaning- and
    polarity-safe. Idempotent. Returns the input unchanged when nothing applies."""
    if not text or not text.strip():
        return text
    out = text
    low = out.lower()
    for needle, repl in _ALL:
        if needle in low:
            out = _replace_phrase(out, needle, repl)
            low = out.lower()
    # Tidy spacing a dropped phrase may have left.
    out = re.sub(r"\s{2,}", " ", out).strip()
    out = re.sub(r"\s+([.,;:])", r"\1", out)
    # Re-capitalise sentence starts (a dropped/rewritten lead-in can leave a lowercase opener).
    # Boundary = terminator + space; the '. ' guard avoids touching decimals like $448.4M.
    out = re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), out)
    return out
