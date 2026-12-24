"""
Cleans flan-t5-xl generated text before insertion into schema fields.

T5 artifacts this handles:
  1. "A:" / "Answer:" / "Title:" output-prefix echo (from Q&A training)
  2. Markdown formatting (**bold**, *italic*, ## headers)
  3. Repetition loops  (word word word word)
  4. Mid-word truncation at token budget boundary
  5. Suspiciously empty or single-word output

For title/section_title fields we also apply title-case normalisation.
"""
from __future__ import annotations

import re

from prompt_builder.models import PromptTaskType

# ── Per-task character limits (display in UI, not tokens) ─────────────────────

_MAX_CHARS: dict[PromptTaskType, int] = {
    PromptTaskType.TITLE: 80,
    PromptTaskType.DESCRIPTION: 200,
    PromptTaskType.SECTION_TITLE: 40,
    PromptTaskType.INSIGHT_TEXT: 400,
    PromptTaskType.NARRATIVE_SUMMARY: 500,
    PromptTaskType.RECOMMENDATION: 300,
    PromptTaskType.FORECAST_COMMENTARY: 500,
}

# ── Compiled patterns ──────────────────────────────────────────────────────────

# Common T5 output-prefix patterns to strip
_PREFIX_RE = re.compile(
    r"^(A:|Answer:|Title:|Summary:|Description:|Output:|Result:|Response:|Label:)\s*",
    re.IGNORECASE,
)

# Markdown formatting
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*", re.DOTALL)
_ITALIC_RE = re.compile(r"\*(.+?)\*", re.DOTALL)
_HEADER_RE = re.compile(r"^#{1,6}\s+", re.MULTILINE)

# Repetition loop: same word appearing 3+ times consecutively
_LOOP_RE = re.compile(r"\b(\w+)(\s+\1){2,}", re.IGNORECASE)

# Trailing ellipsis / partial punctuation from truncation
_TRAILING_PUNCT = re.compile(r"[.,;:\s]+$")


def clean_generated_text(raw: str, task_type: PromptTaskType) -> str:
    """
    Clean transformer output for safe use in a schema field.

    Returns an empty string if the result is unusable — the caller
    should fall back to the deterministic value from SemanticMetadata.
    """
    if not raw:
        return ""

    text = raw.strip()
    if not text:
        return ""

    # 1. Strip known output-prefix patterns
    text = _PREFIX_RE.sub("", text).strip()

    # 2. Strip markdown
    text = _BOLD_RE.sub(r"\1", text)
    text = _ITALIC_RE.sub(r"\1", text)
    text = _HEADER_RE.sub("", text)
    text = text.strip()

    # 3. Remove repetition loops
    text = _LOOP_RE.sub(r"\1", text)

    # 4. For single-value short fields (title, section header), keep first line only
    if task_type in (PromptTaskType.TITLE, PromptTaskType.SECTION_TITLE):
        # Take first line, then first sentence fragment (no period expected in titles)
        text = text.split("\n")[0].strip()
        # Strip trailing sentence punctuation that doesn't belong in a title
        text = text.rstrip(".,;:!?")
        text = _smart_title_case(text)

    # 5. Truncate at last complete word within the character budget
    max_chars = _MAX_CHARS.get(task_type, 300)
    if len(text) > max_chars:
        text = _truncate_at_word(text, max_chars)

    text = text.strip()

    # 6. Reject if output is suspiciously unusable
    if len(text) < 3:
        return ""
    # Single long "word" with no spaces (garbled output) — reject for non-title types
    if " " not in text and len(text) > 40 and task_type not in (PromptTaskType.TITLE, PromptTaskType.SECTION_TITLE):
        return ""

    return text


def _smart_title_case(text: str) -> str:
    """
    Title-case each word, but preserve ALL-CAPS abbreviations (e.g. 'KPI', 'YoY').
    """
    if not text:
        return text
    words = text.split()
    result = []
    for w in words:
        # Keep abbreviations uppercase; capitalise everything else
        if w.isupper() and len(w) > 1:
            result.append(w)
        else:
            result.append(w.capitalize())
    return " ".join(result)


def _truncate_at_word(text: str, max_chars: int) -> str:
    """
    Truncate to the last complete word that fits within max_chars.
    Appends "..." only when a meaningful truncation occurs.
    """
    if len(text) <= max_chars:
        return text
    truncated = text[:max_chars]
    last_space = truncated.rfind(" ")
    if last_space > max_chars // 2:
        truncated = truncated[:last_space]
    # Strip trailing partial punctuation before appending ellipsis
    truncated = _TRAILING_PUNCT.sub("", truncated)
    return truncated + "..."
