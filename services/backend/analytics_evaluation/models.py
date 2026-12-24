"""
Phase 70 — Analytics Evaluation & Benchmarking Framework: data contracts.

Plain, serialisable dataclasses, matching the style of ``business_plausibility.models`` and
``executive_business_reasoning.models``. Nothing here computes; every evaluator module inspects an
already-rendered dashboard schema (the exact JSON the frontend already consumes, on disk at
``data/dashboards/*.json``) and reports through these types. No LLM, no re-running the analytics
pipeline with live objects — this framework audits the SHIPPED ARTIFACT, deterministically.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# ── Failure taxonomy (Step 2) — stable codes used across every evaluator, the scorecard, and
# every report. Extensible: add a new F0xx here, never repurpose an existing code. ──────────────
FAILURE_CODES: dict[str, str] = {
    "F001": "Wrong headline KPI",
    "F002": "Money bias",
    "F003": "Recommendation unsupported",
    "F004": "Duplicate reasoning",
    "F005": "Forecast generic",
    "F006": "Business objective missing",
    "F007": "Driver unsupported",
    "F008": "Confidence inconsistent",
    "F009": "Executive summary contradicts dashboard",
    "F010": "Risk unrelated",
    "F011": "No actionable recommendation",
    "F012": "Over-focus on one KPI",
    "F013": "Percentage misuse",
    "F014": "Contribution exceeds logical bounds",
    "F015": "Impossible KPI",
    "F016": "Domain mismatch",
    "F017": "Knowledge pack ignored",
    "F018": "Metric selected because of absolute magnitude only",
    "F019": "Repeated sentence",
    "F020": "Narrative not executive level",
}

SEVERITY_HIGH, SEVERITY_MEDIUM, SEVERITY_LOW = "high", "medium", "low"


@dataclass(frozen=True)
class Finding:
    """One evaluator finding — always a named failure code, never a bare complaint."""
    code: str
    severity: str
    subject: str
    message: str

    def to_dict(self) -> dict:
        return {"code": self.code, "label": FAILURE_CODES.get(self.code, self.code),
                "severity": self.severity, "subject": self.subject, "message": self.message}


@dataclass(frozen=True)
class KPIRecord:
    metric: str
    format: str = ""          # "currency" | "percent" | "number" | "compact" | ...
    value: float | None = None
    change_pct: float | None = None


@dataclass(frozen=True)
class DriverRecord:
    title: str
    metric: str = ""
    contribution_pct: float | None = None
    confidence: float | None = None
    evidence: str = ""


@dataclass(frozen=True)
class RiskRecord:
    title: str
    metric: str = ""
    severity: float | None = None
    confidence: float | None = None
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True)
class RecommendationRecord:
    title: str
    metric: str = ""
    action: str = ""
    rationale: str = ""
    expected_impact: str = ""
    confidence: float | None = None
    supporting_drivers: tuple[str, ...] = ()
    supporting_risks: tuple[str, ...] = ()
    supporting_forecasts: tuple[str, ...] = ()


@dataclass(frozen=True)
class ForecastRecord:
    metric: str
    confidence: float | None = None
    quality_label: str = ""
    horizon: int | None = None
    has_scenarios: bool = False


@dataclass(frozen=True)
class ConfidenceRecord:
    score: float | None = None
    label: str = ""
    factors: dict[str, float] = field(default_factory=dict)   # forecastConfidence, entityConfidence, ...
    reasons: tuple[str, ...] = ()


@dataclass
class ParsedDashboard:
    """One dashboard, normalized from its raw rendered schema. Every field is honestly empty/None
    when the source schema doesn't carry it — never fabricated to fill a gap."""
    dashboard_id: str
    file_name: str
    domain: str                      # canonical domain key, or "unclassified"
    dataset_id: str = ""
    generated_date: str = ""         # ISO date, from file mtime (no explicit field is authored)
    headline: str = ""
    executive_summary: str = ""
    kpis: list[KPIRecord] = field(default_factory=list)
    drivers: list[DriverRecord] = field(default_factory=list)
    risks: list[RiskRecord] = field(default_factory=list)
    recommendations: list[RecommendationRecord] = field(default_factory=list)
    forecasts: list[ForecastRecord] = field(default_factory=list)
    confidence: ConfidenceRecord = field(default_factory=ConfidenceRecord)
    generated_fresh: bool = False    # True when this phase created it (a missing domain)
    raw: dict = field(default_factory=dict)


@dataclass
class DashboardScore:
    dashboard_id: str
    domain: str
    dimension_scores: dict[str, float] = field(default_factory=dict)
    overall: float = 0.0
    findings: list[Finding] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"dashboardId": self.dashboard_id, "domain": self.domain,
                "dimensionScores": {k: round(v, 1) for k, v in self.dimension_scores.items()},
                "overall": round(self.overall, 1),
                "findings": [f.to_dict() for f in self.findings]}


# Executive scorecard dimensions (Step 9) — stable order, used by scorecard.py and every report.
SCORE_DIMENSIONS = (
    "headline_quality", "business_relevance", "objective_alignment", "recommendation_quality",
    "driver_quality", "forecast_quality", "executive_readability", "knowledge_pack_usage",
    "confidence_reliability", "business_plausibility",
)
