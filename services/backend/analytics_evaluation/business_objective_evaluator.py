"""
Phase 70, Step 3/6 — Business Objective Evaluator.

For the 5 domains the mission names explicit expected executive concepts for (HR, CRM, Finance,
Marketing, Manufacturing — ``_lexicon.DOMAIN_EXPECTED_CONCEPTS``), checks whether each concept is
discussed ANYWHERE in the dashboard's own text (headline, executive summary, driver/risk/
recommendation titles and evidence) — a keyword presence check, not a semantic judgement. Every
other domain has no authored expected-concept list yet, so objective coverage is honestly reported
``None`` (n/a), never guessed.
"""
from __future__ import annotations

from ._lexicon import DOMAIN_EXPECTED_CONCEPTS, HR_PAYROLL_TOKEN, text_has_any
from .models import Finding, ParsedDashboard


def _combined_text(dash: ParsedDashboard) -> str:
    # KPI tiles are a real, first-class way a dashboard "discusses" a concept — a domain whose
    # narrative (drivers/risks/recommendations) is empty this period can still legitimately track
    # Retention/Attrition as headline KPI tiles; excluding KPI names would unfairly score that as
    # "missing" when the concept is plainly visible on the dashboard.
    parts = [dash.headline, dash.executive_summary]
    parts += [k.metric for k in dash.kpis]
    parts += [f"{d.title} {d.evidence}" for d in dash.drivers]
    parts += [f"{r.title} {' '.join(r.evidence)}" for r in dash.risks]
    parts += [f"{r.title} {r.rationale} {r.action}" for r in dash.recommendations]
    return " ".join(p for p in parts if p).lower()


def evaluate_business_objectives(dash: ParsedDashboard) -> tuple[float | None, list[Finding]]:
    """(coverage_pct or None, findings) — coverage is the share of this domain's expected
    executive concepts that appear anywhere in the dashboard's own text."""
    concepts = DOMAIN_EXPECTED_CONCEPTS.get(dash.domain)
    if not concepts:
        return None, []

    text = _combined_text(dash)
    findings: list[Finding] = []
    present = 0
    for concept, keywords in concepts.items():
        if text_has_any(text, keywords):
            present += 1
        else:
            findings.append(Finding(
                "F006", "medium", dash.dashboard_id,
                f"Expected {dash.domain.upper()} executive concept '{concept}' is not discussed "
                f"anywhere in this dashboard (headline, summary, drivers, risks, or recommendations)."))

    if dash.domain == "hr" and HR_PAYROLL_TOKEN in text:
        if "attrition" not in text and "retention" not in text:
            findings.append(Finding(
                "F006", "high", dash.dashboard_id,
                "Payroll is discussed but neither Retention nor Attrition are — payroll appears to "
                "be dominating the HR narrative unnecessarily (Step 3's own named check)."))

    coverage_pct = 100.0 * present / len(concepts)
    return coverage_pct, findings
