"""
Phase 36.5.8 / 36.5.9 — Curation orchestrator + report.

Runs the relevance governance over a generated package: filters dashboard KPIs, dedupes
charts, strips filler, enforces the slide budget — then reports what was removed and the
resulting signal density. Relevance runs BEFORE the fact gate and AFTER the narrative
authority, so it curates a package that is already correct and consistent.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .chart_dedupe import dedupe_charts
from .filler_detector import filler_subtitle, is_filler
from .kpi_filter import filter_dashboard_kpis
from .relevance_engine import score_kpi, score_slide
from .slide_budget import enforce_budget


@dataclass
class CurationReport:
    executive_relevance_score: float
    signal_density: float
    removed_metrics: list[str] = field(default_factory=list)
    removed_slides: list[str] = field(default_factory=list)
    removed_charts: list[str] = field(default_factory=list)
    kept_kpis: list[str] = field(default_factory=list)
    final_slide_count: int = 0

    def to_dict(self) -> dict:
        return {
            "executiveRelevanceScore": round(self.executive_relevance_score, 3),
            "signalDensity": round(self.signal_density, 3),
            "removedMetrics": self.removed_metrics,
            "removedSlides": self.removed_slides,
            "removedCharts": self.removed_charts,
            "keptKpis": self.kept_kpis,
            "finalSlideCount": self.final_slide_count,
        }


def _strip_filler(slides: list[dict]) -> tuple[list[dict], list[str]]:
    """Remove filler slides; carry each one's title onto the next real slide as a subtitle."""
    removed: list[str] = []
    out: list[dict] = []
    pending: str | None = None
    for s in slides:
        if isinstance(s, dict) and is_filler(s):
            removed.append(str(s.get("title", "")))
            pending = pending or filler_subtitle(s)
            continue
        if pending and isinstance(s, dict) and not s.get("transitionSubtitle"):
            s["transitionSubtitle"] = pending
            pending = None
        out.append(s)
    return out, removed


def curate_package(by_kind: dict[str, dict], *, ranking=None,
                   narrative_metrics: set[str] | None = None,
                   deck: str = "executive") -> CurationReport:
    nm = narrative_metrics or set()
    removed_metrics: list[str] = []
    removed_slides: list[str] = []
    removed_charts: list[str] = []
    kept_kpis: list[str] = []
    survivors: list[float] = []

    # ── dashboard KPI curation (36.5.2 / 36.5.7) ────────────────────────────────────
    dash = by_kind.get("dashboard")
    if dash:
        kr = filter_dashboard_kpis(dash, ranking=ranking, narrative_metrics=nm)
        removed_metrics = kr.removed
        kept_kpis = kr.kept
        for d in kr.decisions:
            if d.kept:
                survivors.append(d.score)

    # ── presentation curation: dedupe → filler → budget (36.5.3/4/5) ────────────────
    pres = by_kind.get("presentation")
    if pres and isinstance(pres.get("slides"), list):
        def sfn(s):
            return score_slide(s, ranking=ranking, narrative_metrics=nm)
        slides = pres["slides"]
        slides, removed_charts = dedupe_charts(slides, score_fn=sfn)
        slides, removed_fillers = _strip_filler(slides)
        slides, removed_budget = enforce_budget(slides, deck, score_fn=sfn)
        pres["slides"] = slides
        pres["slideCount"] = len(slides)
        removed_slides = [t for t in (removed_fillers + removed_budget) if t]
        survivors.extend(sfn(s) for s in slides)

    final_count = len(pres["slides"]) if (pres and isinstance(pres.get("slides"), list)) else 0
    avg = sum(survivors) / len(survivors) if survivors else 0.0
    high = sum(1 for s in survivors if s >= 0.5)
    density = high / len(survivors) if survivors else 0.0

    report = CurationReport(
        executive_relevance_score=avg, signal_density=density,
        removed_metrics=removed_metrics, removed_slides=removed_slides,
        removed_charts=removed_charts, kept_kpis=kept_kpis, final_slide_count=final_count)

    # 36.5.9 — stamp on every surface (extends the trust/debug output)
    for sch in by_kind.values():
        if sch is not None:
            sch["executiveRelevance"] = report.to_dict()
    return report
