"""Phase 44 — the canonical NarrativeGraph: one truth, three artifacts.
Phase 45 — the executive Thesis: the single narrative spine all three artifacts open on."""
from .build import compose_from_decision_layer, compose_from_findings, compose_thesis
from .inject_layouts import build_layout_slides, inject_layout_slides
from .render_memo import build_memo_from_graph
from .render_dashboard import build_dashboard_from_graph
from .models import (
    Decision,
    Direction,
    Driver,
    Evidence,
    Fact,
    Forecast,
    Implication,
    NarrativeGraph,
    Opportunity,
    Polarity,
    Risk,
    Situation,
    Thesis,
)

__all__ = [
    "NarrativeGraph", "Fact", "Driver", "Risk", "Opportunity", "Forecast",
    "Implication", "Evidence", "Decision", "Direction", "Polarity",
    "Situation", "Thesis",
    "compose_from_decision_layer", "compose_from_findings", "compose_thesis",
    "build_layout_slides", "inject_layout_slides",
    "build_memo_from_graph", "build_dashboard_from_graph",
]
