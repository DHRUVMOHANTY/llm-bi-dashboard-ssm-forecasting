"""
The validation gate that keeps the LLM honest (Phase 21, slice 2).

An LLM rewrite is accepted only if it is a clean, bounded piece of prose that invents
nothing. Three checks, any failure → reject (keep the deterministic original):

  1. **shape**  — non-empty, not absurdly long for the slot, quotes stripped.
  2. **no column echo** — rejects raw ``snake_case`` column names leaking through
     (reuses the presentation builder's gate).
  3. **number guard** — every numeric token in the output must already appear in the
     original text or the grounding facts. This is the hard guarantee that the LLM
     cannot fabricate a figure: if it didn't come from the data, it doesn't ship.
"""

from __future__ import annotations

import re

from schema_assembler.presentation_builder import _COLUMN_ECHO_RE

_NUM = re.compile(r"\d[\d.,]*")
_QUOTES = "\"'“”‘’`"


def validate_refinement(new: str, original: str, facts: str, max_words: int = 14) -> str | None:
    """Return the cleaned, accepted text, or None if the rewrite must be rejected."""
    if not new:
        return None
    text = new.strip().strip(_QUOTES).strip()
    # flan-t5 sometimes echoes the prompt scaffold — cut at the first newline.
    text = text.splitlines()[0].strip() if text else text
    if len(text) < 3 or len(text.split()) > max_words:
        return None
    if _COLUMN_ECHO_RE.search(text):
        return None
    allowed = set(_NUM.findall(original)) | set(_NUM.findall(facts))
    for token in _NUM.findall(text):
        if token not in allowed:
            return None                # invented number → reject
    return text
