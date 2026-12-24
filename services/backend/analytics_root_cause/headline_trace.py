"""
Phase 71, Step 1/3 — Headline Decision Trace + Root Cause Tree.

Reconstructs Candidate KPIs -> Ranking Scores -> Executive Objective Match -> Final Selection for a
dashboard's headline. Where the dashboard's domain resolves to a real, on-disk Knowledge Pack
(independent of whether the ORIGINAL dataset file still exists — packs are static, file-based), the
ranking step is LIVE-VERIFIED: real authored ``importance``/``concept_role`` values are read for
every candidate KPI, giving Step 3's "true root cause" worked example (e.g. Attrition 0.85 vs
Payroll 0.65) real numbers instead of asserted ones. Degrades honestly (``live_verified=False``,
no fabricated numbers) when the pack can't be resolved.
"""
from __future__ import annotations

from analytics_evaluation._lexicon import DOMAIN_EXPECTED_CONCEPTS, text_has_any
from analytics_evaluation.models import ParsedDashboard

from .models import DecisionStep, DecisionTrace

# domain -> candidate (org, business_unit) pack keys to try, in order. Mirrors the actual
# resolved_domain values observed live via qa_engine.run_all this session (e.g. Finance resolves
# to bu="hpcl_finance", Northwind to bu="retail") rather than a guessed 1:1 domain-name mapping.
_PACK_CANDIDATES: dict[str, tuple[tuple[str, str], ...]] = {
    "hr": (("generic", "hr"),),
    "crm": (("generic", "crm"),),
    "marketing": (("generic", "marketing"), ("generic", "hpcl_marketing")),
    "finance": (("generic", "hpcl_finance"), ("generic", "finance")),
    "manufacturing": (("generic", "manufacturing"),),
    "logistics": (("generic", "logistics"),),
    "saas": (("generic", "saas"),),
    "retail": (("generic", "hpcl_retail"), ("generic", "retail")),
    "pipeline": (("generic", "hpcl_pipeline"),),
    "lpg": (("generic", "hpcl_lpg"),),
    "supply_chain": (("generic", "hpcl_supply_chain"),),
    "northwind": (("generic", "retail"),),
    "chinook": (("generic", "saas"), ("generic", "retail")),
    "superstore": (("generic", "retail"),),
}


def _pack_for_domain(domain: str):
    from enterprise_knowledge import get_store
    store = get_store()
    for org, bu in _PACK_CANDIDATES.get(domain, ()):
        try:
            pack = store.get(org, bu)
        except Exception:
            pack = None
        if pack is not None and pack.concepts:
            return pack
    return None


def _resolve_concept_by_text(name: str, pack):
    key = (name or "").strip().lower()
    key_snake = key.replace(" ", "_")
    if key_snake in pack.concepts:
        return pack.concepts[key_snake]
    for concept in pack.concepts.values():
        if concept.name.lower() == key:
            return concept
        if key in (a.lower() for a in concept.aliases):
            return concept
    return None


def trace_headline(dash: ParsedDashboard) -> DecisionTrace:
    steps: list[DecisionStep] = []
    kpi_names = [k.metric for k in dash.kpis if k.metric]
    steps.append(DecisionStep("candidate_kpis", "KPI tiles rendered on this dashboard",
                               ", ".join(kpi_names) if kpi_names else "none"))

    pack = _pack_for_domain(dash.domain)
    live_verified = False
    ranked: list[tuple[str, float, str]] = []
    if pack is not None:
        for name in kpi_names:
            concept = _resolve_concept_by_text(name, pack)
            if concept is not None:
                ranked.append((name, concept.importance, concept.concept_role))
        live_verified = bool(ranked)

    if live_verified:
        ranked.sort(key=lambda t: -t[1])
        desc = "; ".join(f"{name}={importance:.2f} ({role})" for name, importance, role in ranked)
        steps.append(DecisionStep("ranking_scores",
                                   f"Authored importance/role per candidate KPI, live-resolved "
                                   f"against the '{pack.key}' Knowledge Pack, highest first", desc))
    else:
        steps.append(DecisionStep(
            "ranking_scores",
            "No candidate KPI resolved against a live Knowledge Pack for this domain — either the "
            "domain has no authored pack, or none of the rendered KPI names matched an authored "
            "concept/alias.", ""))

    concepts = DOMAIN_EXPECTED_CONCEPTS.get(dash.domain)
    if concepts:
        matched = [c for c, kws in concepts.items() if text_has_any(dash.headline, kws)]
        obj_desc = f"matched: {', '.join(matched)}" if matched else "headline names none of this domain's expected executive concepts"
    else:
        obj_desc = "n/a — no mission-authored expected-concept checklist for this domain"
    steps.append(DecisionStep("objective_match", "Headline vs domain's expected executive concepts", obj_desc))

    if live_verified and ranked:
        headline_low = (dash.headline or "").lower()
        headline_kpi = next((name for name, _, _ in ranked if name.lower() in headline_low), None)
        top_kpi = ranked[0][0]
        if headline_kpi and headline_kpi != top_kpi:
            steps.append(DecisionStep(
                "reasoning_score",
                f"Headline names '{headline_kpi}', but '{top_kpi}' has the higher authored "
                f"importance among candidates — the headline did not select the top-ranked KPI.",
                f"{headline_kpi} vs {top_kpi}"))
        elif headline_kpi == top_kpi:
            steps.append(DecisionStep(
                "reasoning_score", "Headline correctly selected the highest-importance candidate KPI.",
                top_kpi))

    steps.append(DecisionStep("final_selection", "Rendered headline", dash.headline or "(none)"))
    return DecisionTrace(dashboard_id=dash.dashboard_id, subject="headline", steps=tuple(steps),
                          live_verified=live_verified)
