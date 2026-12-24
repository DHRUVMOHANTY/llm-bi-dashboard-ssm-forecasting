"""
Metric intelligence contracts (Phase 22, slice 2).

Turns a flat list of measures into **semantically ranked business metrics**. Every
measure gets a role (inferred from its additivity / format / calculated-ness, never its
name), an importance tier and score, and each fact exposes a headline / secondary /
supporting split. This metadata is the single source of truth downstream systems consume
so KPI cards, chart priority, the stat-climax slide, and narrative weighting all agree on
"what matters most" — the way a Looker/Power BI model designates a primary measure.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class MetricRole(str, Enum):
    """The semantic role of a measure — inferred from metadata, not its name."""
    DERIVED_STRATEGIC = "derived_strategic"      # Revenue/Profit: calculated/derived additive currency
    CURRENCY_ADDITIVE = "currency_additive"      # a stored additive money column
    RATIO = "ratio"                              # a derived ratio (Margin %) — recomposed
    COUNT = "count"                              # a business count (# orders, # customers)
    OPERATIONAL_VOLUME = "operational_volume"    # additive non-currency volume (Quantity, Freight)
    PER_UNIT = "per_unit"                        # semi-additive per-unit rate (Unit Price/Cost)
    INVENTORY_LEVEL = "inventory_level"          # semi-additive snapshot (Units In Stock, Reorder)
    RATIO_RAW = "ratio_raw"                      # a stored ratio column (Discount) — supporting only
    OTHER = "other"


# Role → (tier, base importance score). Higher score = more decision-relevant.
ROLE_TIER_SCORE: dict[MetricRole, tuple[int, float]] = {
    MetricRole.DERIVED_STRATEGIC: (1, 95.0),
    MetricRole.CURRENCY_ADDITIVE: (1, 88.0),
    MetricRole.RATIO:             (2, 72.0),
    MetricRole.COUNT:             (2, 66.0),
    MetricRole.OPERATIONAL_VOLUME:(3, 48.0),
    MetricRole.PER_UNIT:          (4, 30.0),
    MetricRole.INVENTORY_LEVEL:   (4, 26.0),
    MetricRole.RATIO_RAW:         (4, 28.0),
    MetricRole.OTHER:             (4, 20.0),
}


class MetricProfile(BaseModel):
    """The reusable metric-metadata record — one per measure."""
    name: str
    role: MetricRole
    tier: int                                    # 1 (strategic) … 4 (supporting)
    importance_score: float                      # 0–100, deterministic
    derived: bool = False                        # expression over other measures
    is_calculated: bool = False                  # synthesized from physical columns (Revenue)
    headline_candidate: bool = False             # eligible to lead a fact
    forecast_target: bool = False                # additive + a time spine exists
    fact_entity: str | None = None
    format_hint: str = "number"


class FactMetrics(BaseModel):
    """The headline / secondary / supporting split for one fact entity."""
    fact_entity: str
    headline_measure: str | None = None
    secondary_measures: list[str] = Field(default_factory=list)
    supporting_measures: list[str] = Field(default_factory=list)


class MetricRanking(BaseModel):
    """The full ranked view of a model's metrics — the downstream source of truth."""
    profiles: list[MetricProfile] = Field(default_factory=list)
    facts: list[FactMetrics] = Field(default_factory=list)

    # ── lookups ──────────────────────────────────────────────────────────────────
    def profile(self, name: str) -> MetricProfile | None:
        for p in self.profiles:
            if p.name == name:
                return p
        return None

    def score(self, name: str) -> float:
        p = self.profile(name)
        return p.importance_score if p else 0.0

    def ranked_names(self) -> list[str]:
        """All measures, most important first (stable)."""
        return [p.name for p in sorted(self.profiles, key=_sort_key)]

    def fact(self, fact_entity: str) -> FactMetrics | None:
        for f in self.facts:
            if f.fact_entity == fact_entity:
                return f
        return None

    def ranked_for_fact(self, fact_entity: str) -> list[str]:
        """headline → secondary → supporting for a fact, in importance order."""
        f = self.fact(fact_entity)
        if f is None:
            return []
        out: list[str] = []
        if f.headline_measure:
            out.append(f.headline_measure)
        out.extend(f.secondary_measures)
        out.extend(f.supporting_measures)
        return out

    def rank(self, names: list[str]) -> list[str]:
        """Order an arbitrary set of measure names by importance (unknowns last, stable)."""
        idx = {p.name: _sort_key(p) for p in self.profiles}
        return sorted(names, key=lambda n: idx.get(n, (9, 0.0, n)))


def _sort_key(p: MetricProfile):
    # Higher score first; tie-break by tier then name for determinism.
    return (-p.importance_score, p.tier, p.name)
