"""
Fail-closed quarantine (requirements #1, #2, #3).

When the canonical-fact gate cannot make a package self-consistent (a metric still shows
multiple values or directions, or the consistency score is below the floor), the package MUST
NOT render as if it were trustworthy. Instead we strip the contradictory narrative blocks down
to what is provably canonical — the headline, the governed decision card, and the verified KPI
figures — and stamp an explicit notice. An honest skeleton beats a confident contradiction.

This is the behaviour an enterprise buyer demands and the previous build lacked: the old gate
computed "0/100, blocked" and shipped the contradictory deck anyway.
"""
from __future__ import annotations

# legacy narrative blocks that carry the un-reconciled, contradictory prose
_STRIP_KEYS = (
    "executiveInsights", "narrativeArc", "forecastNarrative", "recommendations",
    "outlook", "highlights", "analysis", "executiveSummary",
)

# Memo sections that are auto-generated narrative (withheld on quarantine). The governed
# decision chain — Decision Required / Expected Outcomes / Execution Plan — is kept, because
# the notice promises "the traceable decision are shown".
_NARRATIVE_MEMO_SECTIONS = {
    "executive summary", "key drivers", "emerging risks", "growth opportunities",
    "forecast outlook", "strategic recommendations", "supporting evidence",
}


def quarantine_surface(schema: dict, *, headline: str, reason: str, score: int) -> list[str]:
    """Degrade one surface to an honest skeleton, in place. Keeps the governed decision/
    evidence/outcome/execution cards and the structured KPIs; removes contradictory prose."""
    if not isinstance(schema, dict):
        return []
    changed: list[str] = []

    # 1. remove the contradictory legacy narrative blocks
    for k in _STRIP_KEYS:
        if k in schema:
            schema.pop(k, None)
            changed.append(f"stripped {k}")

    # 1b. DASHBOARD — the narrative actually renders as insight-type widgets, not just the
    # stripped top-level keys. Remove them so the "narrative withheld" notice is TRUE; keep
    # KPI/chart/forecast/decision widgets (the verified figures + traceable decision).
    widgets = schema.get("widgets")
    if isinstance(widgets, list):
        before = len(widgets)
        widgets[:] = [w for w in widgets
                      if not isinstance(w, dict) or w.get("type") != "insight"]
        if len(widgets) != before:
            changed.append(f"stripped {before - len(widgets)} insight widget(s)")

    # 1c. MEMO — the narrative actually renders as section paragraphs. Drop the auto-generated
    # narrative sections; keep the metrics block and the governed decision chain.
    sections = schema.get("sections")
    if isinstance(sections, list) and schema.get("metrics") is not None:
        before = len(sections)
        sections[:] = [s for s in sections if not isinstance(s, dict)
                       or (s.get("title") or "").strip().lower() not in _NARRATIVE_MEMO_SECTIONS]
        if len(sections) != before:
            changed.append(f"stripped {before - len(sections)} narrative memo section(s)")

    # 2. neutralise the legacy decisionLayer prose blocks (keep the governed leadershipDecision)
    dl = schema.get("decisionLayer")
    if isinstance(dl, dict):
        for k in ("briefing", "drivers", "risks", "recommendations", "forecastOutlook"):
            if k in dl and k != "leadershipDecision":
                dl.pop(k, None)

    # 3. drop contradictory prose-bearing slides from a presentation, keep governed/structural ones
    slides = schema.get("slides")
    if isinstance(slides, list):
        keep_types = {"hero", "kpi", "chart", "forecast", "decisionRecommendation",
                      "decisionEvidence", "outcomeScenarios", "executionRoadmap", "summary"}
        before = len(slides)
        slides[:] = [s for s in slides if not isinstance(s, dict) or s.get("type") in keep_types]
        if len(slides) != before:
            schema["slideCount"] = len(slides)
            changed.append(f"removed {before - len(slides)} narrative slide(s)")

    # 4. stamp the explicit, visible notice + flag
    schema["quarantined"] = True
    schema["governanceNotice"] = {
        "headline": headline or "Verified figures only",
        "message": ("This package did not pass the cross-surface consistency gate, so its "
                    "auto-generated narrative was withheld. Only verified headline figures and "
                    "the traceable decision are shown."),
        "reason": reason,
        "consistencyScore": score,
    }
    changed.append("stamped governance quarantine notice")
    return changed
