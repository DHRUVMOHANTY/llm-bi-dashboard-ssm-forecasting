"""
Dashboard quality score (Phase 22.5, slice 8 — the final slice).

Before a dashboard is finalised, grade it the way a reviewer would: did it answer the
prompt, lead with strategic metrics, say something diverse, offer good filters, project
the future when asked, and lay out cleanly? Every input is an existing runtime output
(intent, section plan, metric ranking, the slice-6 briefing, the ExecutiveFilterSet, the
slice-5 forecasts, the rendered widgets) — no new analysis, connector-agnostic.

Produces a `DashboardQualityScore` with component scores + strengths/weaknesses/
recommendations, and a ``renderable`` verdict. A low score triggers bounded auto-repair
in the builder (add a supported-but-missing section); we only ever fail when no honest
repair can help — we never fabricate a section the data can't support.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from metric_intelligence.models import MetricRanking
from .models import DashboardTheme
from .section_planner import _THEME_SECTION

# Component weights (normalised over the components that actually apply to this dashboard).
_WEIGHTS = {
    "prompt_coverage": 0.25,
    "metric_quality": 0.20,
    "layout_quality": 0.20,
    "insight_diversity": 0.15,
    "filter_coverage": 0.10,
    "forecast_coverage": 0.10,
}
_RENDER_THRESHOLD = 0.50
_STRONG, _WEAK = 0.75, 0.50

# section id → theme (reverse of _THEME_SECTION) for mapping rendered sections back.
_SECTION_THEME = {sid: theme for theme, (sid, *_rest) in _THEME_SECTION.items()}

_RECO = {
    "prompt_coverage": "Cover more of the requested themes (some are unsupported by this data).",
    "metric_quality": "Lead with strategic metrics (Revenue/Profit/Margin) over operational ones.",
    "insight_diversity": "Diversify insights across categories; avoid repeating one story.",
    "filter_coverage": "Offer a few more high-quality executive filters.",
    "forecast_coverage": "Add a forecast section for the requested outlook.",
    "layout_quality": "Balance the sections and tighten the executive layout.",
}


class DashboardQualityScore(BaseModel):
    overall_score: float
    component_scores: dict[str, float] = Field(default_factory=dict)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    renderable: bool = True
    repairs_applied: list[str] = Field(default_factory=list)


def rendered_themes(rendered_section_ids) -> set[str]:
    return {(_SECTION_THEME[sid].value) for sid in rendered_section_ids if sid in _SECTION_THEME}


def missing_supported_themes(intent, section_plan, rendered_section_ids) -> list[str]:
    """Requested themes the model CAN support but that didn't render — the repairable gap."""
    done = set(rendered_section_ids)
    out = []
    for sec in section_plan.supported():
        if sec.theme in {t.value for t in intent.themes} and sec.id not in done \
                and sec.id not in ("kpi_overview",):
            out.append(sec.theme)
    return out


# ── component scores ───────────────────────────────────────────────────────────────

def _prompt_coverage(intent, rendered_section_ids, briefing_categories) -> float:
    requested = {t.value for t in intent.themes}
    if not requested:
        return 1.0
    covered = set(rendered_themes(rendered_section_ids))
    # kpi_overview always covers REVENUE.
    if "kpi_overview" in rendered_section_ids:
        covered.add(DashboardTheme.REVENUE.value)
    # A theme is also covered when it surfaces as an Executive Summary insight (slice 6
    # folds risk/opportunity into the briefing rather than a separate section).
    covered |= {c for c in (briefing_categories or set()) if c in requested}
    return round(len(covered & requested) / len(requested), 3)


def _metric_quality(ranking: MetricRanking, kpi_measures, headline) -> float:
    if not kpi_measures:
        return 0.0
    prof = {p.name: p for p in ranking.profiles}
    strategic = sum(1 for m in kpi_measures if prof.get(m) and prof[m].tier in (1, 2))
    share = strategic / len(kpi_measures)
    revenue_first = 1.0 if (headline and prof.get(headline) and prof[headline].tier == 1) else 0.7
    return round(0.7 * share + 0.3 * revenue_first, 3)


def _filter_coverage(primary_filters) -> float:
    if not primary_filters:
        return 0.0
    count_score = min(len(primary_filters) / 4.0, 1.0)
    avg_score = sum(getattr(f, "score", 0.0) for f in primary_filters) / len(primary_filters)
    return round(0.5 * count_score + 0.5 * min(avg_score, 1.0), 3)


def _forecast_coverage(forecast_requested, forecast_supported, forecast_rendered):
    """None when not applicable (excluded from the average — no penalty)."""
    if not forecast_requested:
        return None
    if not forecast_supported:
        return None                     # requested but data can't support it → no penalty
    return 1.0 if forecast_rendered else 0.4


def _layout_quality(rendered_count, headline_strategic, has_exec_summary, widgets_per_section) -> float:
    # section balance: 3–7 sections reads well; too few/many is worse.
    if rendered_count >= 4:
        balance = 1.0 if rendered_count <= 7 else 0.7
    elif rendered_count == 3:
        balance = 0.8
    else:
        balance = 0.5
    hierarchy = 1.0 if headline_strategic else 0.6
    readability = 1.0 if has_exec_summary else 0.6
    # density: average widgets/section in a comfortable 1–6 band.
    if widgets_per_section:
        avg = sum(widgets_per_section.values()) / len(widgets_per_section)
        density = 1.0 if 1.0 <= avg <= 6.0 else 0.6
    else:
        density = 0.4
    return round(0.3 * balance + 0.25 * hierarchy + 0.25 * readability + 0.2 * density, 3)


def score_dashboard(
    *, intent, section_plan, ranking, kpi_measures, headline, diversity_score,
    primary_filters, forecast_requested, forecast_supported, forecast_rendered,
    has_exec_summary, rendered_section_ids, widgets_per_section, repairs_applied=None,
    briefing_categories=None,
) -> DashboardQualityScore:
    prof = {p.name: p for p in ranking.profiles}
    headline_strategic = bool(headline and prof.get(headline) and prof[headline].tier in (1, 2))

    comps: dict[str, float | None] = {
        "prompt_coverage": _prompt_coverage(intent, rendered_section_ids, briefing_categories),
        "metric_quality": _metric_quality(ranking, kpi_measures, headline),
        "insight_diversity": round(min(max(diversity_score, 0.0), 1.0), 3),
        "filter_coverage": _filter_coverage(primary_filters),
        "forecast_coverage": _forecast_coverage(forecast_requested, forecast_supported, forecast_rendered),
        "layout_quality": _layout_quality(len(rendered_section_ids), headline_strategic,
                                          has_exec_summary, widgets_per_section),
    }
    applicable = {k: v for k, v in comps.items() if v is not None}
    wsum = sum(_WEIGHTS[k] for k in applicable)
    overall = round(sum(v * _WEIGHTS[k] for k, v in applicable.items()) / wsum, 3) if wsum else 0.0

    strengths = [k for k, v in applicable.items() if v >= _STRONG]
    weaknesses = [k for k, v in applicable.items() if v < _WEAK]
    recommendations = [_RECO[k] for k in weaknesses if k in _RECO]

    return DashboardQualityScore(
        overall_score=overall,
        component_scores={k: round(v, 3) for k, v in applicable.items()},
        strengths=strengths, weaknesses=weaknesses, recommendations=recommendations,
        renderable=overall >= _RENDER_THRESHOLD,
        repairs_applied=list(repairs_applied or []))
