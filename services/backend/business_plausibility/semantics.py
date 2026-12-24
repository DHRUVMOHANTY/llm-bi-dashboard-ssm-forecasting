"""
Phase 66B Ruleset 3 — Business Semantic Validation.

Deterministic, keyword-based overreach detection — explicitly NOT a general NLU/entailment system
(no LLM, per the mission brief). It targets one specific, well-defined failure pattern: a
narrative sentence naming a METRIC alongside a CONCLUSION that metric cannot, by itself, support
(e.g. "Payroll Cost is rising" does not imply "Workforce Capability" — that requires independent
training/performance/skill evidence). A rule only fires when a metric-keyword and a
conclusion-keyword appear in the SAME sentence and no evidence-keyword appears anywhere in the
surrounding text — a conservative bar chosen to minimise false positives over a small, curated set
of known overreach patterns rather than to catch every possible unsupported claim.
"""

from __future__ import annotations

from dataclasses import dataclass

from .models import RULE_BUSINESS_SEMANTICS, SEVERITY_MEDIUM, PlausibilityIssue


@dataclass(frozen=True)
class _SemanticRule:
    name: str
    metric_keywords: frozenset[str]
    conclusion_keywords: frozenset[str]
    evidence_keywords: frozenset[str]
    explanation: str


# A small, curated set of known overreach patterns — bounded and named, not an attempt at
# general-purpose semantic reasoning. Extend by adding a rule, never by loosening the match bar.
_RULES: tuple[_SemanticRule, ...] = (
    _SemanticRule(
        name="cost_implies_capability",
        metric_keywords=frozenset({"payroll", "compensation", "salary", "headcount", "labor cost", "wage"}),
        conclusion_keywords=frozenset({"capability", "competent", "skilled workforce", "workforce quality",
                                       "talent quality", "expertise"}),
        evidence_keywords=frozenset({"training", "performance", "skill", "productivity", "certification",
                                     "competency", "output per"}),
        explanation="A cost/headcount metric does not by itself establish workforce capability without "
                    "independent training, performance, or productivity evidence.",
    ),
    _SemanticRule(
        name="growth_implies_leadership",
        metric_keywords=frozenset({"revenue growth", "sales growth", "revenue is growing", "revenue rose"}),
        conclusion_keywords=frozenset({"market leader", "market leadership", "dominant position",
                                       "beating competitors", "outperforming the market"}),
        evidence_keywords=frozenset({"market share", "competitor", "benchmark", "relative to peers"}),
        explanation="Revenue growth alone does not establish market leadership without competitor or "
                    "market-share evidence.",
    ),
    _SemanticRule(
        name="spend_implies_loyalty",
        metric_keywords=frozenset({"ad spend", "marketing spend", "campaign spend", "advertising budget"}),
        conclusion_keywords=frozenset({"brand loyalty", "customer loyalty", "brand strength"}),
        evidence_keywords=frozenset({"retention", "repeat purchase", "nps", "satisfaction", "churn"}),
        explanation="Marketing/ad spend does not by itself establish brand or customer loyalty without "
                    "retention or satisfaction evidence.",
    ),
    _SemanticRule(
        name="volume_implies_quality",
        metric_keywords=frozenset({"shipment volume", "order volume", "units shipped", "throughput"}),
        conclusion_keywords=frozenset({"service quality", "customer experience", "operational excellence"}),
        evidence_keywords=frozenset({"on-time", "damage rate", "loss rate", "satisfaction", "complaint"}),
        explanation="Volume/throughput alone does not establish service quality without on-time, damage, "
                    "or complaint-rate evidence.",
    ),
)


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in text.replace("!", ".").replace("?", ".").split(".") if s.strip()]


def collect_texts(bundle, briefing, decision_pkg) -> list[tuple[str, str]]:
    """(subject, text) pairs pulled from every narrative surface this rule can see."""
    out: list[tuple[str, str]] = []
    for r in (getattr(bundle, "risks", None) or []):
        for field_name in ("impact", "mitigation"):
            t = getattr(r, field_name, "") or ""
            if t:
                out.append((f"risk:{getattr(r, 'title', getattr(r, 'metric', '?'))}", t))
    for rec in (getattr(bundle, "recommendations_v2", None) or []):
        for field_name in ("rationale", "action"):
            t = getattr(rec, field_name, "") or ""
            if t:
                out.append((f"recommendation:{getattr(rec, 'title', getattr(rec, 'metric', '?'))}", t))
    if briefing is not None:
        for field_name in ("headline", "situation", "complication", "outlook"):
            t = getattr(briefing, field_name, "") or ""
            if t:
                out.append((f"briefing.{field_name}", t))
    if decision_pkg is not None:
        t = getattr(decision_pkg, "recommended_action", "") or ""
        if t:
            out.append(("decision.recommended_action", t))
    return out


def check_business_semantics(bundle, briefing, decision_pkg) -> list[PlausibilityIssue]:
    """Ruleset 3: reject narrative statements that jump from a metric to a conclusion the
    metric alone cannot support, per the curated rule set above."""
    issues: list[PlausibilityIssue] = []
    texts = collect_texts(bundle, briefing, decision_pkg)
    for subject, text in texts:
        low = text.lower()
        for rule in _RULES:
            if any(ev in low for ev in rule.evidence_keywords):
                continue   # evidence present anywhere in this text — the jump is supported
            for sentence in _sentences(text):
                s_low = sentence.lower()
                has_metric = any(mk in s_low for mk in rule.metric_keywords)
                has_conclusion = any(ck in s_low for ck in rule.conclusion_keywords)
                if has_metric and has_conclusion:
                    issues.append(PlausibilityIssue(
                        rule=RULE_BUSINESS_SEMANTICS, severity=SEVERITY_MEDIUM, subject=subject,
                        message=f"Unsupported semantic jump ({rule.name}): \"{sentence.strip()}.\" "
                                f"{rule.explanation}",
                    ))
    return issues
