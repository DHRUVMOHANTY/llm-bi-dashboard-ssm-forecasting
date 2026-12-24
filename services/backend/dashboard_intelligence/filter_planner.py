"""
Executive filter planner (Phase 22.5, slice 3).

A dashboard's filter bar is a curation problem, not an enumeration problem: a real model
has dozens of categorical columns, but an executive wants the five that actually move the
analysis — Date, Region/Country, Category, Product, Segment. So we *rank* candidate
dimensions and split them into a small **primary** set (rendered by default) and a
**secondary** set (available, but tucked away). A filter bar with 5 excellent filters
beats one with 25 mediocre ones.

Ranking blends four deterministic signals, all model-derived (never column-name hardcoded):
  • dimension quality   — `semantic_validation.score_dimension` (slice 3): is it a real
                          analytical slice-by, or a free-text/identity attribute?
  • drill importance    — `drill_intelligence` (slice 8): is it a level in a drill
                          hierarchy (Country▸City, Category▸Product)? parents rank higher.
  • prompt relevance    — does it match a requested theme / focus chip in the intent?
  • cardinality fit     — a filter wants a handful of choices, not 1 and not thousands.

Fan-safe by construction: candidates come from the selector's reachable, quality-screened
dimension set, so every filter is a legitimate, joinable predicate on the primary grain.
"""
from __future__ import annotations

from typing import Callable

from pydantic import BaseModel, Field

from metric_engine.models import MetricCatalog
from metric_intelligence.models import MetricRanking
from semantic_model.models import SemanticModel

from .intent import _THEME_LEXICON, _kw_match
from .models import DashboardIntent

# Composite weights (sum = 1.0). Quality leads — a bad slice-by is never a good filter,
# however well it matches the prompt.
_W_QUALITY, _W_DRILL, _W_INTENT, _W_CARD = 0.40, 0.20, 0.25, 0.15

# A filter must clear this to render at all (mediocre filters are dropped, not demoted).
_MIN_SCORE = 0.34
# Primary filters must be genuinely excellent.
_PRIMARY_MIN_SCORE = 0.52


class ExecutiveFilter(BaseModel):
    """One ranked, render-ready filter."""
    id: str
    field: str                              # business dimension / time-dimension name
    label: str
    type: str                               # "date_range" | "multiselect"
    options: list[str] = Field(default_factory=list)
    score: float = 0.0
    tier: str = "secondary"                 # "primary" | "secondary"
    reasons: list[str] = Field(default_factory=list)   # provenance (why it ranked)


class ExecutiveFilterSet(BaseModel):
    """The curated filter bar: a focused primary set + an available secondary set.

    The runtime may expose ``all()``; the executive dashboard renders ``primary_filters``
    by default and keeps ``secondary_filters`` one click away."""
    primary_filters: list[ExecutiveFilter] = Field(default_factory=list)
    secondary_filters: list[ExecutiveFilter] = Field(default_factory=list)

    def all(self) -> list[ExecutiveFilter]:
        return [*self.primary_filters, *self.secondary_filters]


def plan_filters(
    model: SemanticModel, catalog: MetricCatalog, ranking: MetricRanking,
    intent: DashboardIntent, graph=None,
    distinct_values: Callable[[str], list[str]] | None = None,
    primary_cap: int = 5, secondary_cap: int = 10,
) -> ExecutiveFilterSet:
    """Rank candidate dimensions into a curated ExecutiveFilterSet."""
    from semantic_cognition_adapter.selectors import focus_dimensions, primary_time_dimension

    drill_imp = _drill_importance(model, graph)
    candidates: list[ExecutiveFilter] = []

    # 1) Time → a date-range filter. The universal executive filter; always a top primary.
    time_dim = primary_time_dimension(model)
    if time_dim:
        candidates.append(ExecutiveFilter(
            id=f"flt_{_slug(time_dim)}", field=time_dim, label=time_dim,
            type="date_range", score=1.0, reasons=["primary time dimension"]))

    # 2) Categorical / geographic slice-bys — reachable + quality-screened by the selector.
    keep = set(focus_dimensions(model, limit=60))
    dim_index = {d.name: d for d in model.all_dimensions()}
    for name in keep:
        d = dim_index.get(name)
        if d is None or d.kind not in ("categorical", "geographic"):
            continue
        score, reasons = _score_filter(d, model, drill_imp, intent)
        if score < _MIN_SCORE:
            continue
        options = (distinct_values(name) if distinct_values else []) or []
        candidates.append(ExecutiveFilter(
            id=f"flt_{_slug(name)}", field=name, label=name, type="multiselect",
            options=options, score=round(score, 3), reasons=reasons))

    # Rank: time first (score 1.0), then by composite. Stable by name for determinism.
    candidates.sort(key=lambda f: (-f.score, f.field))

    # Curate primary vs secondary. A multiselect with no resolvable options is demoted
    # (an empty filter is worse than no filter), but kept as secondary for transparency.
    primary: list[ExecutiveFilter] = []
    secondary: list[ExecutiveFilter] = []
    for f in candidates:
        usable = f.type == "date_range" or bool(f.options)
        excellent = f.score >= _PRIMARY_MIN_SCORE
        if usable and excellent and len(primary) < primary_cap:
            f.tier = "primary"
            primary.append(f)
        elif len(secondary) < secondary_cap:
            f.tier = "secondary"
            secondary.append(f)

    return ExecutiveFilterSet(primary_filters=primary, secondary_filters=secondary)


# ── scoring ───────────────────────────────────────────────────────────────────────

def _score_filter(d, model, drill_imp, intent) -> tuple[float, list[str]]:
    from semantic_validation.dimension_quality import score_dimension

    quality = score_dimension(d)
    drill = drill_imp.get(d.name, 0.0)
    rel = _intent_relevance(d, model, intent)
    card = _cardinality_fit(d)

    score = _W_QUALITY * quality + _W_DRILL * drill + _W_INTENT * rel + _W_CARD * card
    reasons: list[str] = []
    if quality >= 0.7:
        reasons.append("high-quality slice-by")
    if drill >= 0.6:
        reasons.append("drill hierarchy level")
    if rel >= 1.0:
        reasons.append("matches requested theme")
    elif rel >= 0.5:
        reasons.append("matches prompt focus")
    if card >= 1.0:
        reasons.append("ideal cardinality")
    return score, reasons


def _intent_relevance(d, model: SemanticModel, intent: DashboardIntent) -> float:
    """1.0 if the dimension (or its entity) matches an explicitly-requested theme;
    0.5 if it matches a focus chip; else 0.0."""
    ent = model.entity(d.ref.table) if d.ref else None
    hay = (d.name + " " + (ent.name if ent else "")).lower()
    theme_kw = dict(_THEME_LEXICON)
    for theme in intent.themes:
        if theme.value not in intent.matched:
            continue                                    # only explicitly-requested themes
        if any(_kw_match(hay, kw) for kw in theme_kw.get(theme, [])):
            return 1.0
    for chip in intent.focus:
        if _kw_match(hay, chip.lower()):
            return 0.5
    return 0.0


def _cardinality_fit(d) -> float:
    """A good filter offers a handful of choices: not a single value, not thousands."""
    if d.is_high_cardinality:
        return 0.2
    card = d.cardinality
    if card is None:
        return 0.5
    if card < 2:
        return 0.0
    if card <= 30:
        return 1.0
    if card <= 60:
        return 0.6
    return 0.3


def _drill_importance(model: SemanticModel, graph) -> dict[str, float]:
    """dim name → importance from drill hierarchies: a level scores higher the closer it is
    to the top (the natural entry point). Max across all paths it appears in."""
    from drill_intelligence import detect_drill_paths

    out: dict[str, float] = {}
    for path in detect_drill_paths(model, graph):
        n = max(len(path.levels), 1)
        for i, level in enumerate(path.levels):
            imp = 1.0 - (i / n) * 0.6                   # top level 1.0 → leaf ~0.4
            out[level] = max(out.get(level, 0.0), round(imp, 3))
    return out


def _slug(name: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in name.lower()).strip("_")
