"""
Phase 66B Ruleset 5 — Narrative Validation (duplication / circular reasoning).

Deterministic text comparison only — no LLM. Two failure patterns:

1. **Duplicated statements** — the same (or near-same) bullet appearing twice across risks,
   recommendations, or the briefing's priorities, which reads as padding/repetition to an
   executive rather than distinct evidence.
2. **Circular reasoning** — a single object's own fields restating each other verbatim (e.g. a
   risk's "impact" and "mitigation" text being identical), which is a degenerate authoring/
   templating bug rather than a report saying anything.
"""

from __future__ import annotations

from .models import RULE_NARRATIVE_DUPLICATION, SEVERITY_LOW, PlausibilityIssue

_JACCARD_DUPLICATE_THRESHOLD = 0.85


def _normalize(text: str) -> set[str]:
    return {w for w in "".join(c.lower() if c.isalnum() or c.isspace() else " " for c in text).split() if w}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


def collect_bullets(bundle, briefing) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for r in (getattr(bundle, "risks", None) or []):
        t = getattr(r, "impact", "") or ""
        if t:
            out.append((f"risk:{getattr(r, 'title', getattr(r, 'metric', '?'))}.impact", t))
    for rec in (getattr(bundle, "recommendations_v2", None) or []):
        t = getattr(rec, "action", "") or ""
        if t:
            out.append((f"recommendation:{getattr(rec, 'title', getattr(rec, 'metric', '?'))}.action", t))
    for i, p in enumerate(getattr(briefing, "priorities", None) or []):
        if p:
            out.append((f"briefing.priorities[{i}]", p))
    return out


def _known_metrics(bundle) -> list[str]:
    figures = getattr(bundle, "figures", None)
    registry = getattr(figures, "figures", None) if figures is not None else None
    return sorted((registry or {}).keys(), key=len, reverse=True)   # longest-first avoids partial hits


def _mentioned_metric(text: str, metrics: list[str]) -> str | None:
    low = text.lower()
    for m in metrics:
        if m.lower() in low:
            return m
    return None


def check_duplicate_narrative(bundle, briefing) -> list[PlausibilityIssue]:
    """Ruleset 5a: flag near-duplicate bullets across risks/recommendations/priorities.

    A shared sentence TEMPLATE applied to two genuinely different metrics (e.g. "Monitor X for
    directional confirmation..." for both Revenue and Customer Count) is legitimate — each bullet
    conveys distinct information about a different subject — not padding. This only flags a pair
    as duplicated when they are near-identical AND either name the SAME metric, or neither names a
    recognizable metric at all (so there's no legitimate subject difference to explain the
    similarity)."""
    issues: list[PlausibilityIssue] = []
    metrics = _known_metrics(bundle)
    bullets = collect_bullets(bundle, briefing)
    seen: list[tuple[str, str, set[str], str | None]] = []
    for subject, text in bullets:
        tokens = _normalize(text)
        mentioned = _mentioned_metric(text, metrics)
        for other_subject, other_text, other_tokens, other_mentioned in seen:
            if _jaccard(tokens, other_tokens) < _JACCARD_DUPLICATE_THRESHOLD:
                continue
            if mentioned and other_mentioned and mentioned != other_mentioned:
                continue   # same template, different (legitimate) subject — not a duplicate
            issues.append(PlausibilityIssue(
                rule=RULE_NARRATIVE_DUPLICATION, severity=SEVERITY_LOW,
                subject=f"{subject} / {other_subject}",
                message=(f"Near-duplicate statements: \"{text.strip()}\" repeats "
                         f"\"{other_text.strip()}\" (from {other_subject})."),
                action_taken="flagged for de-duplication",
            ))
            break
        seen.append((subject, text, tokens, mentioned))
    return issues


def check_circular_reasoning(bundle) -> list[PlausibilityIssue]:
    """Ruleset 5b: a single risk/recommendation whose own fields restate each other verbatim."""
    issues: list[PlausibilityIssue] = []
    for r in (getattr(bundle, "risks", None) or []):
        impact = (getattr(r, "impact", "") or "").strip()
        mitigation = (getattr(r, "mitigation", "") or "").strip()
        if impact and mitigation and impact.lower() == mitigation.lower():
            issues.append(PlausibilityIssue(
                rule=RULE_NARRATIVE_DUPLICATION, severity=SEVERITY_LOW,
                subject=f"risk:{getattr(r, 'title', getattr(r, 'metric', '?'))}",
                message="Risk impact and mitigation text are identical — circular, says nothing new.",
                action_taken="flagged for review",
            ))
    for rec in (getattr(bundle, "recommendations_v2", None) or []):
        rationale = (getattr(rec, "rationale", "") or "").strip()
        action = (getattr(rec, "action", "") or "").strip()
        if rationale and action and rationale.lower() == action.lower():
            issues.append(PlausibilityIssue(
                rule=RULE_NARRATIVE_DUPLICATION, severity=SEVERITY_LOW,
                subject=f"recommendation:{getattr(rec, 'title', getattr(rec, 'metric', '?'))}",
                message="Recommendation rationale and action text are identical — circular, says "
                         "nothing new.",
                action_taken="flagged for review",
            ))
    return issues
