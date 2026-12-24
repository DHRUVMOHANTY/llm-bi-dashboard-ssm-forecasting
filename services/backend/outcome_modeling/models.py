"""
Phase 38 — Impact Simulation & Outcome Modeling · models.

Answers the one question the platform still couldn't: "what happens if we actually do it?"
These structures hold QUALITATIVE outcome scenarios (best / base / worst), a decision-impact
translation, an expanded cost of inaction, and the executive Q&A.

Cardinal rule (38.4 / 38.11): NO fabricated precision. A scenario says "growth resumes slowly",
never "revenue grows 17.3%". When confidence is weak the model says so ("Outcome uncertain —
insufficient evidence to estimate impact") rather than inventing an upside. This is a reasoning
layer over the DecisionPackage / EvidenceGraph — it runs no forecasting and no causal analysis.
"""
from __future__ import annotations

from dataclasses import dataclass, field

BEST = "best"
BASE = "base"
WORST = "worst"


@dataclass
class ScenarioCase:
    """One case of the outcome (best / base / worst) — qualitative, with its risk framing."""
    label: str                          # best | base | worst
    narrative: str                      # the qualitative outcome ("growth resumes slowly")
    upside: str = ""
    downside: str = ""
    risk_drivers: list[str] = field(default_factory=list)
    likelihood: str = "plausible"       # likely | plausible | unlikely | uncertain

    def to_dict(self) -> dict:
        return {"label": self.label, "narrative": self.narrative, "upside": self.upside,
                "downside": self.downside, "riskDrivers": self.risk_drivers,
                "likelihood": self.likelihood}


@dataclass
class OutcomeScenario:
    """38.2 — the action-level scenario container (best/base/worst as qualitative fields)."""
    name: str                           # the recommended action
    description: str
    expected_outcome: str               # the realistic (base) expectation
    best_case: str
    base_case: str
    worst_case: str
    confidence: str                     # Low | Moderate | High
    time_horizon: str                   # qualitative range, e.g. "12–24 months"

    def to_dict(self) -> dict:
        return {"name": self.name, "description": self.description,
                "expectedOutcome": self.expected_outcome, "bestCase": self.best_case,
                "baseCase": self.base_case, "worstCase": self.worst_case,
                "confidence": self.confidence, "timeHorizon": self.time_horizon}


@dataclass
class DecisionImpact:
    """38.3 — the recommendation translated into an expected outcome."""
    recommended_action: str
    expected_benefit: str
    cost_of_inaction: str
    expected_time_to_effect: str
    confidence: str
    evidence_links: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"recommendedAction": self.recommended_action,
                "expectedBenefit": self.expected_benefit,
                "costOfInaction": self.cost_of_inaction,
                "expectedTimeToEffect": self.expected_time_to_effect,
                "confidence": self.confidence, "evidenceLinks": self.evidence_links}


@dataclass
class OutcomeModel:
    """The whole Phase 38 output for one decision."""
    metric: str
    scenario: OutcomeScenario
    cases: list[ScenarioCase]
    impact: DecisionImpact
    inaction_expansion: list[str]        # 38.6 — tangible bullets
    questions: dict                      # 38.7 — executive Q&A
    uncertain: bool = False              # 38.11 — weak (Low) OR insufficient → show the caveat
    insufficient: bool = False           # no evidence at all → collapse to honest uncertainty

    def card(self) -> dict:
        """38.8 — the Expected Outcome dashboard card."""
        return {"recommendedAction": self.scenario.name,
                "expectedOutcome": self.scenario.expected_outcome,
                "confidence": self.scenario.confidence,
                "timeHorizon": self.scenario.time_horizon,
                "uncertain": self.uncertain, "insufficient": self.insufficient}

    def to_dict(self) -> dict:
        return {"metric": self.metric, "scenario": self.scenario.to_dict(),
                "cases": [c.to_dict() for c in self.cases], "impact": self.impact.to_dict(),
                "inactionExpansion": self.inaction_expansion, "questions": self.questions,
                "uncertain": self.uncertain, "insufficient": self.insufficient,
                "card": self.card()}
