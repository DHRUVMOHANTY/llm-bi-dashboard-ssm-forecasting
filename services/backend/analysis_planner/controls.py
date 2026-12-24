"""
Phase 27 S2 — Studio control authority over the investigation plan.

`PlanControls` carries the AI Studio's *explicit* semantic selections (theme emphasis,
risk/growth lean, archetype, focus columns, mode override). This module resolves those
selections into the concrete signals the planner reweights on, and adapts the studio's
existing control representations (CommunicationIntent, WorkingPlan) into PlanControls — so
one investigation brain is driven identically whether the user typed a prompt or moved a
control.

Authority order, weakest → strongest: prompt lexicon < data findings < explicit controls.
A control selection cannot be silently overridden by inference — that is the whole point of
a control. The planner enforces this by injecting emphasized themes into the question set and
sorting emphasized questions ahead of the rest.
"""
from __future__ import annotations

from dashboard_intelligence.models import DashboardTheme

from .models import PlanControls

# A risk/growth lean implies which analytical themes to emphasize.
_LEAN_THEMES: dict[str, list[DashboardTheme]] = {
    "risk": [DashboardTheme.RISK],
    "growth": [DashboardTheme.GROWTH, DashboardTheme.OPPORTUNITY],
}

# A selected archetype implies an emphasis too (a risk deck foregrounds downside).
_ARCHETYPE_THEMES: dict[str, list[DashboardTheme]] = {
    "risk_alert": [DashboardTheme.RISK],
    "turnaround": [DashboardTheme.RISK, DashboardTheme.GROWTH],
    "growth_story": [DashboardTheme.GROWTH, DashboardTheme.OPPORTUNITY],
    "opportunity": [DashboardTheme.OPPORTUNITY],
}

# "Operations" is not a DashboardTheme; it maps to the operational/inventory line of inquiry.
_OPERATIONS_ALIASES = {"operations", "operational", "operating"}


def resolve_emphasis(controls: PlanControls | None) -> set[DashboardTheme]:
    """The set of themes the user explicitly emphasized — injected into the plan and sorted
    to the front. Unions explicit theme chips, the risk/growth lean, and the archetype."""
    if controls is None:
        return set()
    out: set[DashboardTheme] = set()
    for raw in controls.emphasis_themes:
        th = _coerce_theme(raw)
        if th is not None:
            out.add(th)
    if controls.risk_growth in _LEAN_THEMES:
        out.update(_LEAN_THEMES[controls.risk_growth])
    if controls.archetype in _ARCHETYPE_THEMES:
        out.update(_ARCHETYPE_THEMES[controls.archetype])
    return out


def _coerce_theme(raw: str) -> DashboardTheme | None:
    """Map a selection string to a DashboardTheme, tolerating aliases ('operations'→inventory)."""
    if not raw:
        return None
    key = raw.strip().lower()
    if key in _OPERATIONS_ALIASES:
        return DashboardTheme.INVENTORY
    try:
        return DashboardTheme(key)
    except ValueError:
        return None


def controls_from_intent(comm) -> PlanControls:
    """Adapt a Phase 19 CommunicationIntent (duck-typed) into PlanControls.

    The intent's risk/growth lean, archetype, and focus chips become control signals so a
    studio prompt and a studio control produce the same emphasis.
    """
    return PlanControls(
        risk_growth=getattr(comm, "risk_growth", None),
        archetype=getattr(comm, "archetype", None),
        focus_dimensions=list(getattr(comm, "focus", []) or []),
    )


def controls_from_working_plan(wp) -> PlanControls:
    """Adapt a studio WorkingPlan (duck-typed) into PlanControls — the conversational path."""
    return PlanControls(
        archetype=getattr(wp, "archetype", None),
        focus_measures=list(getattr(wp, "focus_measures", []) or []),
        focus_dimensions=list(getattr(wp, "focus_dimensions", []) or []),
    )
