"""Phase 71 — Business Objective Decision Trace (F006's Step 1/3)."""
from __future__ import annotations

from analytics_evaluation._lexicon import DOMAIN_EXPECTED_CONCEPTS, text_has_any
from analytics_evaluation.business_objective_evaluator import _combined_text
from analytics_evaluation.models import ParsedDashboard

from .models import DecisionStep, DecisionTrace


def trace_objective(dash: ParsedDashboard) -> DecisionTrace:
    concepts = DOMAIN_EXPECTED_CONCEPTS.get(dash.domain)
    if not concepts:
        return DecisionTrace(dash.dashboard_id, "business_objectives", (
            DecisionStep("objective_checklist",
                         "No mission-authored expected-concept checklist for this domain", "n/a"),), False)

    text = _combined_text(dash)
    present = [c for c, kws in concepts.items() if text_has_any(text, kws)]
    missing = [c for c in concepts if c not in present]
    steps = (
        DecisionStep("objective_checklist", f"Expected executive concepts for '{dash.domain}'",
                     ", ".join(concepts.keys())),
        DecisionStep("coverage_check",
                     "Concepts found in headline/summary/KPI-tiles/drivers/risks/recommendations",
                     ", ".join(present) if present else "none"),
        DecisionStep("missing_concepts", "Concepts not discussed anywhere on this dashboard",
                     ", ".join(missing) if missing else "none"),
    )
    return DecisionTrace(dash.dashboard_id, "business_objectives", steps, True)
