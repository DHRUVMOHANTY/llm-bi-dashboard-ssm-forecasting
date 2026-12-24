"""
Phase 66B — Business Plausibility & Domain Validation Engine: data contracts.

Plain, serialisable dataclasses. Nothing here computes; ``rules.py`` inspects already-computed
objects (``FigureRegistry``, ``ExecutiveBriefing``, ``DecisionPackage``, the Narrative Adapter) and
reports findings through these types. No LLM, no scoring model — every field is either read
directly off an existing object or derived by a named, deterministic rule.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Ruleset identifiers — stable strings used across the validator, the QA engine, and the reports.
RULE_METRIC_RANGE = "metric_range"
RULE_DERIVED_KPI = "derived_kpi"
RULE_BUSINESS_SEMANTICS = "business_semantics"
RULE_FORECAST_PLAUSIBILITY = "forecast_plausibility"
RULE_NARRATIVE_DUPLICATION = "narrative_duplication"
RULE_DOMAIN_CONSTRAINT = "domain_constraint"
RULE_CAUSAL_VALIDITY = "causal_validity"   # v2.0 Task 3/4 — Ruleset 8

SEVERITY_HIGH = "high"
SEVERITY_MEDIUM = "medium"
SEVERITY_LOW = "low"


@dataclass(frozen=True)
class PlausibilityIssue:
    """One confirmed plausibility defect — never a stylistic nitpick.

    ``subject`` names the metric/KPI/statement the issue is about, so a report reader (or an
    automated consumer) can locate exactly what to fix without re-deriving the finding."""
    rule: str
    severity: str
    subject: str
    message: str
    action_taken: str = ""   # what sanitization (if any) was applied, e.g. "value suppressed"

    def to_dict(self) -> dict:
        return {"rule": self.rule, "severity": self.severity, "subject": self.subject,
                "message": self.message, "actionTaken": self.action_taken}


@dataclass
class PlausibilityReport:
    """The full validation result for one canonical analysis. Additive — attached to
    ``CanonicalExecutiveAnalysis.plausibility``; never replaces or mutates the reasoning objects
    it inspects (sanitization, where it happens, is a separate, explicit, logged step — see
    ``validator.sanitize()``)."""
    metric: str = ""
    domain: str = ""
    issues: list[PlausibilityIssue] = field(default_factory=list)
    confidence_score: float = 100.0
    confidence_reasons: list[str] = field(default_factory=list)

    def issues_for(self, rule: str) -> list[PlausibilityIssue]:
        return [i for i in self.issues if i.rule == rule]

    def has_issues(self, rule: str | None = None) -> bool:
        return bool(self.issues_for(rule) if rule else self.issues)

    def to_dict(self) -> dict:
        return {
            "metric": self.metric, "domain": self.domain,
            "issues": [i.to_dict() for i in self.issues],
            "confidenceScore": round(self.confidence_score, 1),
            "confidenceReasons": list(self.confidence_reasons),
        }
