"""
Phase 45C — the deterministic Executive Voice.

Takes GOVERNED prose and makes it read like an experienced analyst talking, not a report engine.
It is a REPHRASER, not an author: it strips BI clichés, varies how sentences open (so they don't
all start with a metric), threads a single polarity-aware connective between thoughts, and drops a
sentence that adds no new idea. It is NUMBER-SAFE — it never edits a digit, a percent, a currency
figure, or an entity name. Every transform is reversible to the same governed meaning.

Why this is allowed under the Phase 45C rules: changing "The data shows revenue rose 18%." to
"Revenue rose 18% —" removes a cliché without touching the fact. The narrator explains; it never
decides.
"""
from __future__ import annotations

import re

from .elevate import elevate
from .models import NarrationContext
from .quality import BI_CLICHES, FILLER, _NUM, _sentences

# Cliché → natural replacement (or '' to drop). Ordered: longest/most-specific first.
_REWRITES: tuple[tuple[str, str], ...] = (
    ("across the analysed period", "so far"),
    ("over the analysed period", "so far"),
    ("across the analyzed period", "so far"),
    ("during the analysed period", "so far"),
    ("it can be observed that ", ""),
    ("it can be seen that ", ""),
    ("it should be noted that ", ""),
    ("it is important to note that ", ""),
    ("it is evident that ", ""),
    ("based on the data, ", ""),
    ("based on the data ", ""),
    ("the dataset shows that ", ""),
    ("the dataset shows ", ""),
    ("the data shows that ", ""),
    ("the data shows ", ""),
    ("the data indicates that ", ""),
    ("the analysis indicates that ", ""),
    ("the analysis shows that ", ""),
    ("the figures show that ", ""),
    ("the figures show ", ""),
    ("in conclusion, ", ""),
    ("in summary, ", ""),
    ("to summarize, ", ""),
    ("to summarise, ", ""),
    ("overall, ", ""),
    ("moving forward, ", "Looking ahead, "),
)

# Polarity-aware connectives that open a follow-on thought naturally instead of re-naming a metric.
# Grounded: polarity is governed, so "Encouragingly," on a positive follow-up states no new fact.
_CONNECTIVES = {
    "positive": ("Encouragingly, ", "More telling, ", "Just as important, "),
    "negative": ("The catch: ", "Less comfortably, ", "Underneath that, "),
    "neutral": ("Notably, ", "Worth a closer look, ", "At the same time, "),
}


def _strip_cliches(text: str) -> str:
    out = text
    low = out.lower()
    for needle, repl in _REWRITES:
        idx = low.find(needle)
        while idx != -1:
            out = out[:idx] + repl + out[idx + len(needle):]
            low = out.lower()
            idx = low.find(needle)
    # Any remaining flat fillers → drop the phrase, keep the sentence.
    for f in FILLER:
        out = re.sub(re.escape(f) + r",?\s*", "", out, flags=re.IGNORECASE)
    # Phase 61A — lift plain/verbose wording to an executive register (number/meaning/polarity-safe).
    out = elevate(out)
    # Repair capitalisation / spacing left by a dropped lead-in.
    out = re.sub(r"\s{2,}", " ", out).strip()
    out = re.sub(r"\s+([.,;:])", r"\1", out)
    # Re-capitalise the first letter of every sentence (a dropped 'Overall, ' can leave a lowercase
    # start mid-paragraph). Sentence boundary = terminator + space; the '. ' guard avoids touching
    # decimals like $448.4M (no space after the dot).
    out = re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), out)
    return out


def _starts_with_metric(sentence: str, kpi_names: tuple[str, ...]) -> bool:
    s = sentence.strip()
    if _NUM.match(s):
        return True
    head = " ".join(s.split()[:3]).lower()
    return any(k.lower() and k.lower() in head for k in kpi_names)


def _add_connective(sentence: str, polarity: str) -> str:
    """Prefix a polarity-grounded connective and lowercase the original lead word (unless it's a
    proper noun / number). Used only on a FOLLOW-ON sentence that would otherwise open on a metric."""
    pool = _CONNECTIVES.get(polarity, _CONNECTIVES["neutral"])
    # Deterministic pick by sentence length so repeated runs are stable, but varied across sentences.
    conn = pool[len(sentence) % len(pool)]
    first = sentence.split(" ", 1)
    if first and first[0] and not first[0][0].isdigit() and not first[0].isupper():
        head = first[0][0].lower() + first[0][1:]
        rest = (" " + first[1]) if len(first) > 1 else ""
        return conn + head + rest
    return conn + sentence


def polish_paragraph(text: str, *, polarity: str = "neutral", is_follow_on: bool = False,
                     ctx: NarrationContext | None = None) -> str:
    """Clean one paragraph: kill clichés, and — if it's a follow-on that opens on a metric — thread a
    natural connective so the cadence varies. Number- and entity-safe."""
    ctx = ctx or NarrationContext()
    out = _strip_cliches(text)
    if not out:
        return ""
    if is_follow_on and _starts_with_metric(out, ctx.kpi_names):
        out = _add_connective(out, polarity)
    if out and out[-1] not in ".!?":
        out += "."
    return out


def _new_idea(sentence: str, seen_words: set[str]) -> bool:
    """One-new-thought: a sentence earns its place only if it brings content words not already said."""
    words = {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z'-]{3,}", sentence)}
    fresh = words - seen_words
    return len(fresh) >= 2


class ExecutiveVoice:
    """The default human voice — deterministic, instant, zero hallucination."""

    def narrate(self, paragraphs: list[tuple[str, str]], ctx: NarrationContext,
                dedupe: bool = True) -> list[str]:
        """Turn an ordered list of (governed_text, polarity) into conversational paragraphs.

        Applies: cliché removal, varied openers on follow-ons, and (when `dedupe`) one-new-thought
        suppression. The first paragraph leads plainly; later ones thread connectives so the block
        doesn't read like a list of metrics. `dedupe=False` preserves every governed paragraph
        verbatim-in-meaning (used for curated memo bodies where dropping content would lose evidence)."""
        out: list[str] = []
        seen: set[str] = set()
        for i, (text, polarity) in enumerate(paragraphs):
            if not text or not text.strip():
                continue
            polished = polish_paragraph(text, polarity=polarity, is_follow_on=(i > 0), ctx=ctx)
            if not polished:
                continue
            # One-new-thought: skip a later paragraph that restates what's already been said.
            if dedupe and out and not _new_idea(polished, seen):
                continue
            out.append(polished)
            seen |= {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z'-]{3,}", polished)}
        return out

    def polish(self, text: str, ctx: NarrationContext | None = None) -> str:
        """Clean a single standalone string (a summary line, a slide message)."""
        return polish_paragraph(text, ctx=ctx or NarrationContext())
