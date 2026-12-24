"""
Phase 71, Step 7 — Failure Cascade.

A fixed, deterministic stage ordering (Headline -> Drivers -> Recommendation -> Forecast ->
Narrative/Summary) mirrors the platform's own actual build order (``studio_session.orchestrator``
resolves the headline metric first, then root-cause/drivers, then the decision package/
recommendations, then forecasts are already computed but rendered alongside, then the executive
summary/story is assembled last). A dashboard whose findings span multiple stages, in that order,
shows an upstream mistake propagating downstream rather than several independent defects.
"""
from __future__ import annotations

from analytics_evaluation.models import DashboardScore

from .models import CascadeChain

STAGE_ORDER: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("headline", ("F001", "F002", "F012", "F018", "F020")),
    ("drivers", ("F007", "F014", "F010")),
    ("recommendation", ("F003", "F011")),
    ("forecast", ("F005",)),
    ("narrative", ("F009", "F004", "F019", "F013", "F008", "F006", "F015", "F016", "F017")),
)

_CODE_TO_STAGE = {code: stage for stage, codes in STAGE_ORDER for code in codes}


def build_cascade(score: DashboardScore) -> CascadeChain | None:
    """None when this dashboard's failures don't span more than one stage — a single-stage
    problem is a defect, not a cascade."""
    codes_present = {f.code for f in score.findings}
    stages_hit = [stage for stage, _ in STAGE_ORDER
                  if any(_CODE_TO_STAGE.get(c) == stage for c in codes_present)]
    if len(stages_hit) < 2:
        return None
    chain = tuple(next(c for c in codes_present if _CODE_TO_STAGE.get(c) == stage) for stage in stages_hit)
    return CascadeChain(dashboard_id=score.dashboard_id, chain=chain, depth=len(stages_hit))


def build_all_cascades(scores: list[DashboardScore]) -> list[CascadeChain]:
    return [c for c in (build_cascade(s) for s in scores) if c is not None]
