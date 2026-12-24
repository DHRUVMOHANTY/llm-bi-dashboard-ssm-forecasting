"""
Cognition profiles — the single source of truth for what a "detail level" means.

A detail level (minimal | medium | detailed) is NOT a slide/widget count preset.
It is a *communication and cognition mode* that changes how the whole system thinks:
narrative depth, visual density, chart complexity, insight granularity, executive
focus, layout variance, pacing, technical depth, forecast detail, and contextual
analysis inclusion.

Every generator (dashboard builder, narrative planner, presentation builder, prompt
builders, frontend renderers) reads ONE CognitionProfile object instead of branching
on the raw verbosity string. Tune the modes here, in one place.

  minimal  → Executive Snapshot   — sparse, hero-led, fast, strongest signal only.
  medium   → Management Review     — balanced, operational, standard storytelling.
  detailed → Strategy Deck         — dense analytical workspace, breakdowns + context.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class CognitionProfile:
    """A complete cognition mode. Read by every generation stage."""

    level: str                       # "minimal" | "medium" | "detailed"
    label: str                       # human description of the mode

    # ── Dashboard widget planner ───────────────────────────────────────────────
    kpi_count: int                   # how many KPI cards
    kpi_spotlight: bool              # hero KPI rendered large + supporting row
    chart_count: int                 # how many chart widgets
    allowed_chart_types: frozenset[str]   # chart-complexity gate
    insight_count: int               # how many insight cards
    include_table: bool              # operational drilldown table on/off

    # ── Forecast detail ────────────────────────────────────────────────────────
    forecast_confidence_interval: bool
    forecast_anomaly_detection: bool

    # ── Narrative / slide planner ──────────────────────────────────────────────
    beats: frozenset[str]            # which presentation beats are allowed
    chart_slide_cap: int             # max chart slides in a deck
    pacing: str                      # "fast" | "balanced" | "dense"

    # ── Prose / technical depth ────────────────────────────────────────────────
    prose_scale: float               # token-budget multiplier for LLM prose
    include_contextual_analysis: bool  # fire the heavier narrative/context prompts

    # ── Frontend rendering density ─────────────────────────────────────────────
    density: str                     # "spacious" | "standard" | "compact"
    grid_row_height: int             # dashboard grid row height (px)
    grid_margin: int                 # dashboard grid gap (px)


# ── The three modes (bold contrast) ─────────────────────────────────────────────

_MINIMAL = CognitionProfile(
    level="minimal",
    label="Executive Snapshot",
    kpi_count=3,
    kpi_spotlight=True,
    chart_count=1,
    allowed_chart_types=frozenset({"line", "bar"}),
    insight_count=1,
    include_table=False,
    forecast_confidence_interval=False,
    forecast_anomaly_detection=False,
    beats=frozenset({"hero", "stat", "kpi", "chart0"}),
    chart_slide_cap=1,
    pacing="fast",
    prose_scale=0.7,
    include_contextual_analysis=False,
    density="spacious",
    grid_row_height=96,
    grid_margin=22,
)

_MEDIUM = CognitionProfile(
    level="medium",
    label="Management Review",
    kpi_count=4,
    kpi_spotlight=False,
    chart_count=3,
    allowed_chart_types=frozenset({"line", "bar", "area", "donut"}),
    insight_count=3,
    include_table=True,
    forecast_confidence_interval=True,
    forecast_anomaly_detection=False,
    beats=frozenset({"hero", "stat", "kpi", "chart0", "chart1", "forecast", "insight"}),
    chart_slide_cap=2,
    pacing="balanced",
    prose_scale=1.0,
    include_contextual_analysis=False,
    density="standard",
    grid_row_height=80,
    grid_margin=14,
)

_DETAILED = CognitionProfile(
    level="detailed",
    label="Strategy Deck",
    kpi_count=6,
    kpi_spotlight=False,
    chart_count=4,
    allowed_chart_types=frozenset(
        {"line", "bar", "area", "donut", "stacked_bar", "bar_horizontal"}
    ),
    insight_count=6,
    include_table=True,
    forecast_confidence_interval=True,
    forecast_anomaly_detection=True,
    beats=frozenset({"hero", "narrative", "stat", "kpi", "chart0", "chart1", "chart2",
                     "forecast", "insight", "recommendation", "summary"}),
    chart_slide_cap=3,
    pacing="dense",
    prose_scale=1.4,
    include_contextual_analysis=True,
    density="compact",
    grid_row_height=72,
    grid_margin=10,
)

_PROFILES: dict[str, CognitionProfile] = {
    "minimal": _MINIMAL,
    "medium": _MEDIUM,
    "detailed": _DETAILED,
}


def get_profile(level: str | None) -> CognitionProfile:
    """Resolve a verbosity string to its CognitionProfile. Unknown → medium."""
    return _PROFILES.get((level or "medium").lower(), _MEDIUM)


def scale_tokens(base: int, profile: CognitionProfile, floor: int = 8) -> int:
    """Scale an LLM token budget by the profile's prose scale (technical depth)."""
    return max(floor, int(round(base * profile.prose_scale)))
