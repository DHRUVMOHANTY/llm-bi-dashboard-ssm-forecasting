"""
Phase 36.5.2 / 36.5.7 — KPI filter + executive dashboard curation.

Suppresses technical and vanity KPIs and caps the executive surface to the few cards that
matter. A KPI survives only on relevance, never on existence.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .relevance_engine import RelevanceScore, score_kpi

_KEEP_THRESHOLD = 0.50
_MAX_EXEC_CARDS = 6


@dataclass
class KpiDecision:
    name: str
    score: float
    kept: bool
    reason: str


@dataclass
class KpiFilterResult:
    kept: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    decisions: list[KpiDecision] = field(default_factory=list)


def _kpi_name(w: dict) -> str:
    return str(w.get("metric") or w.get("title") or w.get("label") or "")


def _is_kpi(w: dict) -> bool:
    return isinstance(w, dict) and w.get("type") == "kpi"


def filter_dashboard_kpis(schema: dict, *, ranking=None,
                          narrative_metrics: set[str] | None = None,
                          max_cards: int = _MAX_EXEC_CARDS) -> KpiFilterResult:
    """Remove technical/vanity KPI widgets and keep only the top `max_cards` by relevance.
    Forecast/projection KPIs are exempt from the cap (a separate section)."""
    res = KpiFilterResult()
    widgets = schema.get("widgets")
    if not isinstance(widgets, list):
        return res

    # score the executive (non-forecast) KPI cards
    scored: list[tuple[dict, RelevanceScore]] = []
    for w in widgets:
        if not _is_kpi(w):
            continue
        if str(w.get("section", "")).startswith("forecast") or w.get("grainLabel"):
            continue                                  # forecast KPIs governed elsewhere
        name = _kpi_name(w)
        sc = score_kpi(name, w.get("format", "number"), ranking=ranking,
                       narrative_metrics=narrative_metrics)
        scored.append((w, sc))

    scored.sort(key=lambda t: t[1].final_score, reverse=True)
    keep_ids: set[int] = set()
    for rank, (w, sc) in enumerate(scored):
        keep = sc.final_score >= _KEEP_THRESHOLD and rank < max_cards
        res.decisions.append(KpiDecision(_kpi_name(w), sc.final_score, keep, sc.reason))
        if keep:
            keep_ids.add(id(w))
            res.kept.append(_kpi_name(w))
        else:
            res.removed.append(_kpi_name(w))

    # rebuild widgets: drop the rejected exec KPI cards, keep everything else untouched
    rejected = {id(w) for w, sc in scored if id(w) not in keep_ids}
    schema["widgets"] = [w for w in widgets if id(w) not in rejected]
    return res
