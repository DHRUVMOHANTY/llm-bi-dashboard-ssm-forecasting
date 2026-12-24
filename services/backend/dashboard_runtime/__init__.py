"""
dashboard_runtime — the live analytical layer that sits BEHIND a generated dashboard.

A generated DashboardSchema is a static snapshot. This package turns it into a
reactive workspace: a single interaction state (the active filter map, which
unifies filter-bar selections AND chart cross-filter clicks) is applied to the
raw rows, and every data-bound widget is recomputed from the filtered subset.

Modules:
  filter_engine     — apply the unified filter state to the raw DataFrame.
  widget_recompute  — recompute each widget's computedData from the filtered df.
  derived_metrics   — (future) runtime-derived measures from the filtered subset.
  narrative_runtime — (future) re-derive insights/narrative for the filtered view.

The deterministic-first principle holds: filtering + recomputation are pure data
operations; no LLM is involved on the interaction path.
"""
from dashboard_runtime.filter_engine import apply_filters
from dashboard_runtime.widget_recompute import recompute_widgets
from dashboard_runtime.narrative_runtime import recompute_narrative

__all__ = ["apply_filters", "recompute_widgets", "recompute_narrative"]
