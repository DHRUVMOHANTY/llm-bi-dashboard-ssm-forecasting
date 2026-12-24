"""
Dashboard intent model (Phase 22.5, slice 1).

A *dashboard* needs a different reading of the prompt than a presentation. A deck has a
single story arc; an executive dashboard is a set of analytical THEMES the viewer asked
to monitor — "sales performance, revenue growth, customer contribution, product
profitability, inventory health, demand forecasting" is six themes, each of which should
become a visible section. This model captures exactly which themes the prompt requested,
so the section planner (slice 2) can prove prompt understanding instead of emitting a
generic two-section dump.

Themes are *requests*, not guarantees: the planner intersects them with what the semantic
model can actually support (you can't show inventory health with no stock measure). That
keeps the layer connector-agnostic — nothing here inspects columns or names a table.
"""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class DashboardTheme(str, Enum):
    """Analytical themes an executive dashboard prompt can request. Ordered for a sensible
    default reading order (top-line → drivers → outlook → risk)."""
    REVENUE = "revenue"
    GROWTH = "growth"
    PROFITABILITY = "profitability"
    CUSTOMER = "customer"
    PRODUCT = "product"
    INVENTORY = "inventory"
    FORECAST = "forecast"
    RISK = "risk"
    OPPORTUNITY = "opportunity"


# The default theme set for a bare / surface-only prompt: a credible executive overview
# that the planner will still prune to what the model supports.
DEFAULT_THEMES: tuple[DashboardTheme, ...] = (
    DashboardTheme.REVENUE,
    DashboardTheme.GROWTH,
    DashboardTheme.CUSTOMER,
    DashboardTheme.FORECAST,
)


class DashboardIntent(BaseModel):
    """The deterministic reading of a dashboard generation prompt.

    `themes` is the ordered set of requested analytical themes. `focus` carries the raw
    focus chips (segments/geographies/measures) for the existing focus-selection path.
    `matched` records, per theme, the prompt token that triggered it — explainability so
    the UI can show *why* a section appears (and the user can correct it)."""

    themes: list[DashboardTheme] = Field(default_factory=list)
    focus: list[str] = Field(default_factory=list)
    risk_growth: str | None = None          # "growth" | "risk" | None (from intent_engine)
    archetype: str | None = None            # narrative archetype hint, if the prompt signalled one
    prompt_driven: bool = False             # True when the prompt explicitly signalled ≥1 theme
    confidence: float = 0.0                 # share of the theme vocabulary the prompt signalled (0–1)
    matched: dict[str, str] = Field(default_factory=dict)   # theme value → trigger token
    raw_prompt: str = ""

    def wants(self, theme: DashboardTheme) -> bool:
        return theme in self.themes


class PlannedSection(BaseModel):
    """One section the dashboard could render, with its score and provenance.

    A section is *included* (rendered) only when the model can actually support it
    (``model_support`` > 0); otherwise it stays in the plan as evidence of what the prompt
    asked for but the data can't answer — input to the prompt-coverage / quality score."""
    id: str
    title: str
    description: str
    theme: str | None = None                # the originating DashboardTheme value
    intent_priority: float = 0.0            # executive weight × explicit/default prompt signal
    model_support: float = 0.0              # 0–1: can the model answer this theme?
    score: float = 0.0                      # intent_priority × model_support
    supported: bool = False                 # model_support > 0
    matched_token: str | None = None        # prompt token that requested this section
    rendered: bool = False                  # the builder actually populated it with widgets


class SectionPlan(BaseModel):
    """The ordered set of sections + prompt-coverage foundation (Phase 22.5 slice 2)."""
    sections: list[PlannedSection] = Field(default_factory=list)
    requested_themes: list[str] = Field(default_factory=list)
    covered_themes: list[str] = Field(default_factory=list)
    prompt_coverage: float = 0.0            # covered / requested (0–1)

    def supported(self) -> list[PlannedSection]:
        return [s for s in self.sections if s.supported]

    def by_theme(self, theme: str) -> PlannedSection | None:
        for s in self.sections:
            if s.theme == theme:
                return s
        return None
