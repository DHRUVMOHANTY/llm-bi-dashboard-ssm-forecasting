"""
Phase 66B — Business Plausibility & Domain Validation Engine.

Deterministic (no LLM), additive validation inserted between Canonical Analysis and Decision
Intelligence (``studio_session/orchestrator.py::_build_canonical_analysis``) and reused by the
Executive QA Engine (``qa_engine/checks.py``) as the source of truth for both live sanitization
and offline auditing — one set of rules, two consumers.

7 rulesets:
  1. Metric range validation      — ``constraints.check_metric_ranges``
  2. Derived KPI validation       — ``derived_kpi.check_derived_kpis``
  3. Business semantic validation — ``semantics.check_business_semantics``
  4. Forecast plausibility        — ``forecast_plausibility.check_forecast_plausibility``
  5. Narrative validation         — ``narrative_dedup.check_duplicate_narrative`` /
                                     ``narrative_dedup.check_circular_reasoning``
  6. Domain constraints           — ``constraints.resolve_range`` (reads each pack's own
                                     authored ``expected_range``/``impossible_values``)
  7. Confidence derivation        — ``confidence.derive_confidence``

See ``validator.validate()`` / ``validator.sanitize()`` for the orchestration entry points.
"""

from .models import (
    RULE_BUSINESS_SEMANTICS,
    RULE_DERIVED_KPI,
    RULE_DOMAIN_CONSTRAINT,
    RULE_FORECAST_PLAUSIBILITY,
    RULE_METRIC_RANGE,
    RULE_NARRATIVE_DUPLICATION,
    SEVERITY_HIGH,
    SEVERITY_LOW,
    SEVERITY_MEDIUM,
    PlausibilityIssue,
    PlausibilityReport,
)
from .validator import sanitize, validate

__all__ = [
    "validate",
    "sanitize",
    "PlausibilityIssue",
    "PlausibilityReport",
    "RULE_METRIC_RANGE",
    "RULE_DERIVED_KPI",
    "RULE_BUSINESS_SEMANTICS",
    "RULE_FORECAST_PLAUSIBILITY",
    "RULE_NARRATIVE_DUPLICATION",
    "RULE_DOMAIN_CONSTRAINT",
    "SEVERITY_HIGH",
    "SEVERITY_MEDIUM",
    "SEVERITY_LOW",
]
