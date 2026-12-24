"""
Phase 33 — Trust & Data Quality Layer.

Sits between raw findings and all output surfaces. Makes it architecturally
impossible for contaminated inputs to reach dashboards, memos, or decks.

Modules:
  33.1 entity_quality         — NULL entity gate (no "None = 98% of Revenue")
  33.2 metric_context_registry — label every figure with its comparison context
  33.3 forecast_validator      — enforce grain labels on forecast values
  33.4 currency_validator      — currency from data not OS locale; default USD
  33.5 column_role_filter      — block technical columns from KPIs
  33.6 archetype_validator     — z-score archetype calibration (flat = steady_state)
  33.7 fact_registry           — suppress repeated facts across memo/deck
  33.8 recommendation_validator — block contradictory/evidenceless recs
  33.9 contradiction_detector   — post-generation cross-surface contradiction scan
"""
from .entity_quality import (
    EntityQualityReport, check_member, check_null_rate,
    validate_dimension_members, is_dimension_suppressed,
)
from .metric_context_registry import (
    MetricContext, MetricContextRegistry, MetricFigure, ConflictReport,
)
from .forecast_validator import (
    ForecastGrainResult, validate_forecast_grain, format_forecast_value,
    check_grain_consistency,
)
from .currency_validator import (
    detect_currency, format_currency_value, get_currency_symbol,
)
from .column_role_filter import (
    is_technical_column, filter_measure_candidates, ColumnRoleReport,
)
from .archetype_validator import (
    ArchetypeCalibration, calibrate_archetype,
)
from .fact_registry import FactRegistry, RegisteredFact
from .recommendation_validator import (
    RecommendationValidationResult, validate_recommendation,
    validate_recommendation_set,
)
from .contradiction_detector import (
    Contradiction, ContradictionReport, detect_contradictions,
)

__all__ = [
    # 33.1
    "EntityQualityReport", "check_member", "check_null_rate",
    "validate_dimension_members", "is_dimension_suppressed",
    # 33.2
    "MetricContext", "MetricContextRegistry", "MetricFigure", "ConflictReport",
    # 33.3
    "ForecastGrainResult", "validate_forecast_grain", "format_forecast_value",
    "check_grain_consistency",
    # 33.4
    "detect_currency", "format_currency_value", "get_currency_symbol",
    # 33.5
    "is_technical_column", "filter_measure_candidates", "ColumnRoleReport",
    # 33.6
    "ArchetypeCalibration", "calibrate_archetype",
    # 33.7
    "FactRegistry", "RegisteredFact",
    # 33.8
    "RecommendationValidationResult", "validate_recommendation",
    "validate_recommendation_set",
    # 33.9
    "Contradiction", "ContradictionReport", "detect_contradictions",
]
