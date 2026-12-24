"""
Semantic Metric Registry — contracts (Analytics Quality Sprint 1).

Plain dataclasses only — no computation lives here (mirrors ``executive_metric_intelligence.
models`` / ``evidence_coverage.models`` / ``business_plausibility.models``).

This registry is a SEMANTIC INTERPRETATION layer only: it decides what KIND of number a
metric is (currency, percentage, ratio, count, index, duration, boolean, score,
forecast-only, or unknown), what it should look like on screen, and whether its current
value is plausible for that kind. It never re-ranks metrics, never changes what a forecast
predicts, never changes a driver/risk/recommendation, and never changes which KPI leads a
dashboard — see SEMANTIC_REGISTRY.md for the full boundary.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class SemanticType(str, Enum):
    """Every detected metric gets exactly one of these (Step 1)."""
    CURRENCY = "currency"
    PERCENTAGE = "percentage"
    RATIO = "ratio"
    COUNT = "count"
    INDEX = "index"
    DURATION = "duration"
    BOOLEAN = "boolean"
    SCORE = "score"
    FORECAST_ONLY = "forecast_only"
    UNKNOWN = "unknown"


class ValidationState(str, Enum):
    VALIDATED = "validated"          # value is within the expected range for its type
    WARNING = "warning"              # value is outside the expected range / mis-formatted
    UNVERIFIABLE = "unverifiable"    # no value supplied, or no range could be determined


@dataclass(frozen=True)
class SemanticClassification:
    """The ONE semantic type assigned to a metric, plus why (Step 2)."""
    name: str
    semantic_type: SemanticType
    confidence: float                 # 0-1
    source: str                       # "ekl" | "format_hint" | "metric_intelligence" | "name_keyword" | "default"
    reasons: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {"name": self.name, "semanticType": self.semantic_type.value,
                "confidence": round(self.confidence, 2), "source": self.source,
                "reasons": list(self.reasons)}


@dataclass(frozen=True)
class RenderRule:
    """How a value of this semantic type should be scaled and displayed (Step 3)."""
    semantic_type: SemanticType
    legacy_format: str                # one of the existing widget "format" strings the
                                       # frontend already renders: currency|percent|number|compact
    scale_factor: float = 1.0         # multiply the raw value by this before display
    decimals: int = 1
    unit_suffix: str = ""             # e.g. " days", " / 10" — appended after the number
    unit_label: str = ""              # a plain-text unit name for the "Unit" column (Step 6)


@dataclass(frozen=True)
class ValidationRange:
    """The plausible range for a metric of a given semantic type (Step 4)."""
    semantic_type: SemanticType
    low: float | None                 # None = no lower bound enforced
    high: float | None                # None = no upper bound enforced
    source: str                       # "ekl" | "type_default"
    description: str = ""             # human-readable, e.g. "0-100%"


@dataclass(frozen=True)
class SemanticWarning:
    """One semantic-integrity problem found on a rendered value (Step 5). Never fatal —
    a warning describes a condition, it never blocks rendering."""
    metric: str
    code: str                          # "impossible_range" | "incorrect_unit" | "format_mismatch"
    message: str
    severity: str = "warning"          # "warning" | "info"

    def to_dict(self) -> dict:
        return {"metric": self.metric, "code": self.code, "message": self.message,
                "severity": self.severity}


@dataclass(frozen=True)
class RenderedMetric:
    """The final Step 6 output for one KPI: value + unit + semantic type + validation state."""
    name: str
    raw_value: float
    display_value: float              # scaled value, ready for the existing legacy formatter
    legacy_format: str
    semantic_type: SemanticType
    unit_label: str
    validation_state: ValidationState
    warning: SemanticWarning | None = None

    def to_dict(self) -> dict:
        return {
            "name": self.name, "rawValue": self.raw_value, "displayValue": self.display_value,
            "format": self.legacy_format, "semanticType": self.semantic_type.value,
            "unit": self.unit_label, "validationState": self.validation_state.value,
            "warning": self.warning.to_dict() if self.warning else None,
        }


@dataclass(frozen=True)
class IntegrityBreakdown:
    """Step 7 — the Semantic Integrity score for one metric, itemized (mirrors
    ``executive_metric_intelligence.models.ImportanceBreakdown``'s own "never a bare
    percentage" discipline)."""
    name: str
    score: float                       # 0-100
    correct_unit: bool
    correct_type: bool
    valid_range: bool
    correct_formatting: bool

    def to_dict(self) -> dict:
        return {"name": self.name, "score": round(self.score, 1),
                "correctUnit": self.correct_unit, "correctType": self.correct_type,
                "validRange": self.valid_range, "correctFormatting": self.correct_formatting}


@dataclass
class SemanticMetricEntry:
    """One row of the Semantic Metric Registry (Step 1) — everything known about a metric,
    independent of any particular value."""
    name: str
    classification: SemanticClassification
    render_rule: RenderRule
    validation_range: ValidationRange

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "classification": self.classification.to_dict(),
            "renderRule": {"legacyFormat": self.render_rule.legacy_format,
                           "scaleFactor": self.render_rule.scale_factor,
                           "decimals": self.render_rule.decimals,
                           "unitSuffix": self.render_rule.unit_suffix,
                           "unitLabel": self.render_rule.unit_label},
            "validationRange": {"low": self.validation_range.low, "high": self.validation_range.high,
                                "source": self.validation_range.source,
                                "description": self.validation_range.description},
        }


@dataclass
class SemanticRegistry:
    """The full registry for one connected source (Step 1) — one entry per detected measure."""
    entries: dict[str, SemanticMetricEntry] = field(default_factory=dict)

    def get(self, name: str) -> SemanticMetricEntry | None:
        return self.entries.get(name)

    def to_dict(self) -> dict:
        return {"metrics": {k: v.to_dict() for k, v in self.entries.items()}}
