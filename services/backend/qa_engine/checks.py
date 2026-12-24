"""
Phase 66A — Executive Intelligence Quality Assurance checks.

This module performs NO reasoning. It reads the outputs of the existing, already-shipped
pipeline (RequestIntelligence.bundle, DecisionPackage, ExecutiveBriefing) and scores them against
the 7 quality checks from the Phase 66A brief. It never computes a driver, risk, recommendation,
or narrative sentence itself — it only inspects what the reasoning engines already produced.

Each check function returns a CheckResult: a list of individual item verdicts plus a 0-1 score.
A check with zero applicable items (e.g. a flat dataset with no material drivers) scores 1.0 and
is marked ``n/a`` — an empty, honest output is not a defect; a fabricated one is.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# ── banned literal fabrication patterns (Phase 66A FIX / driver quality) ──────
_BANNED_LABEL_RE = re.compile(
    r"^\s*(unknown|unnamed(\s*[:_]?\s*\d*)?|nan|none|column\s*\d+|col\s*\d+|index|"
    r"level_\d+|\d+)\s*$",
    re.IGNORECASE,
)


def _is_fabricated_label(value) -> bool:
    """True if `value` looks like a raw dataframe artifact rather than a resolved business
    label: empty, None, NaN, 'Unknown', 'Unnamed: 0', a bare column index, or a bare integer."""
    if value is None:
        return True
    s = str(value).strip()
    if not s:
        return True
    if s.lower() in ("nan", "none", "nat"):
        return True
    return bool(_BANNED_LABEL_RE.match(s))


@dataclass
class ItemVerdict:
    ref: str            # what this verdict is about (e.g. a driver's dimension_value)
    passed: bool
    reason: str = ""


@dataclass
class CheckResult:
    name: str
    verdicts: list = field(default_factory=list)   # list[ItemVerdict]
    applicable: bool = True                        # False -> scored 1.0, marked n/a

    @property
    def score(self) -> float:
        if not self.applicable or not self.verdicts:
            return 1.0
        return sum(1 for v in self.verdicts if v.passed) / len(self.verdicts)

    @property
    def status(self) -> str:
        if not self.applicable:
            return "n/a"
        if not self.verdicts:
            return "n/a"
        return "pass" if self.score >= 0.999 else ("partial" if self.score >= 0.5 else "fail")

    def failures(self) -> list:
        return [v for v in self.verdicts if not v.passed]


# ── 1. Driver Quality ──────────────────────────────────────────────────────────
# driver_engine.models.Driver documents dimension/dimension_value as intentionally None for
# "volume"/"rate" PVM-decomposition drivers (the contribution isn't tied to a dimension member
# at all — it's the price/volume effect itself). Checked and confirmed against driver_engine's
# own model docstring before excluding these — this is NOT the "Driver=None" fabrication the
# brief warns about; it's the documented shape of a different, legitimate driver type.
_NO_DIMENSION_DRIVER_TYPES = {"volume", "rate"}


def check_driver_quality(bundle) -> CheckResult:
    drivers = list(getattr(bundle, "drivers", None) or [])
    if not drivers:
        return CheckResult("driver_quality", applicable=False)
    verdicts = []
    for d in drivers:
        metric = getattr(d, "metric", None)
        dtype = getattr(d, "driver_type", "")
        bad = _is_fabricated_label(metric)
        if dtype not in _NO_DIMENSION_DRIVER_TYPES:
            label = getattr(d, "dimension_value", None)
            bad = bad or _is_fabricated_label(label)
            ref = f"{metric}:{label}"
        else:
            ref = f"{metric}:[{dtype} — no dimension by design]"
        verdicts.append(ItemVerdict(
            ref=ref, passed=not bad,
            reason="" if not bad else f"fabricated-looking driver label on {ref}"))
    return CheckResult("driver_quality", verdicts)


# ── 2. Recommendation Quality ──────────────────────────────────────────────────
def check_recommendation_quality(bundle) -> CheckResult:
    recs = list(getattr(bundle, "recommendations_v2", None) or [])
    if not recs:
        return CheckResult("recommendation_quality", applicable=False)
    verdicts = []
    for r in recs:
        metric = (getattr(r, "metric", "") or "").lower()
        text = f"{getattr(r, 'action', '')} {getattr(r, 'rationale', '')}".lower()
        mentions_metric = bool(metric) and metric in text
        has_entity = bool(getattr(r, "supporting_drivers", None))
        has_business_context = getattr(r, "business_context", None) is not None
        ok = mentions_metric and (has_entity or has_business_context or bool(getattr(r, "supporting_forecasts", None)))
        reason = "" if ok else (
            "does not reference its own metric" if not mentions_metric else
            "no entity/forecast/authored-context evidence — reads as a generic template")
        verdicts.append(ItemVerdict(ref=getattr(r, "title", ""), passed=ok, reason=reason))
    return CheckResult("recommendation_quality", verdicts)


# ── 3. Risk Quality ─────────────────────────────────────────────────────────────
def check_risk_quality(bundle) -> CheckResult:
    risks = list(getattr(bundle, "risks", None) or [])
    if not risks:
        return CheckResult("risk_quality", applicable=False)
    verdicts = []
    for r in risks:
        metric = (getattr(r, "metric", "") or "").lower()
        evidence = list(getattr(r, "evidence", None) or [])
        impact = (getattr(r, "impact", "") or "")
        ok = bool(metric) and bool(evidence) and bool(impact) and metric in impact.lower()
        reason = "" if ok else "missing evidence, empty impact, or impact doesn't name its metric"
        verdicts.append(ItemVerdict(ref=getattr(r, "title", ""), passed=ok, reason=reason))
    return CheckResult("risk_quality", verdicts)


# ── 4. Forecast Quality ─────────────────────────────────────────────────────────
def check_forecast_quality(bundle, decision_pkg, metric: str) -> CheckResult:
    figures = getattr(bundle, "figures", None)
    fig = figures.get(metric) if figures is not None else None
    has_direction = fig is not None and getattr(fig, "forecast_growth", None) is not None
    if not has_direction:
        return CheckResult("forecast_quality", applicable=False)
    business_impl = bool(getattr(decision_pkg, "expected_outcome", "")) if decision_pkg else False
    exec_impl = bool(getattr(decision_pkg, "recommended_action", "")) if decision_pkg else False
    recs = list(getattr(bundle, "recommendations_v2", None) or [])
    has_rec = any(getattr(r, "metric", None) == metric for r in recs) or bool(
        getattr(decision_pkg, "recommended_action", "") not in ("", None))
    verdicts = [
        ItemVerdict("direction", True, ""),   # has_direction already gated applicability
        ItemVerdict("business_implication", business_impl,
                    "" if business_impl else "no expected_outcome on the decision package"),
        ItemVerdict("executive_implication", exec_impl,
                    "" if exec_impl else "no recommended_action on the decision package"),
        ItemVerdict("recommendation", has_rec,
                    "" if has_rec else "forecast has no linked recommendation"),
    ]
    return CheckResult("forecast_quality", verdicts)


# ── 5. Executive Narrative completeness ────────────────────────────────────────
def check_narrative_completeness(briefing, decision_pkg) -> CheckResult:
    """Phase 37.11/37.12's documented honesty path — ``sufficient=False`` — deliberately emits
    empty ``supporting_evidence`` ("Insufficient evidence…") rather than fabricate a claim. That
    is the correct behavior the brief itself asks for ("if evidence is insufficient, say so
    honestly"), so it is excluded from the evidence check, not scored as missing content."""
    verdicts = []
    if briefing is not None:
        verdicts.append(ItemVerdict("briefing.headline", bool(getattr(briefing, "headline", "")), "empty headline"))
        verdicts.append(ItemVerdict("briefing.situation", bool(getattr(briefing, "situation", "")), "empty situation"))
        verdicts.append(ItemVerdict("briefing.complication", bool(getattr(briefing, "complication", "")), "empty complication"))
        verdicts.append(ItemVerdict("briefing.outlook", bool(getattr(briefing, "outlook", "")), "empty outlook"))
    if decision_pkg is not None:
        opt = getattr(decision_pkg, "recommended_option", None)
        rationale = getattr(opt, "rationale", "") if opt else ""
        sufficient = bool(getattr(decision_pkg, "sufficient", True))
        verdicts.append(ItemVerdict("decision.rationale (business meaning)", bool(rationale), "empty rationale"))
        if sufficient:
            evidence = list(getattr(decision_pkg, "supporting_evidence", None) or [])
            verdicts.append(ItemVerdict("decision.supporting_evidence", bool(evidence), "no supporting evidence"))
        verdicts.append(ItemVerdict("decision.expected_outcome (business implication)",
                                    bool(getattr(decision_pkg, "expected_outcome", "")), "empty expected_outcome"))
        verdicts.append(ItemVerdict("decision.recommended_action (decision implication)",
                                    bool(getattr(decision_pkg, "recommended_action", "")), "empty recommended_action"))
    if not verdicts:
        return CheckResult("narrative_completeness", applicable=False)
    return CheckResult("narrative_completeness", verdicts)


# ── 6. Consistency (no contradictions) ─────────────────────────────────────────
_POS_WORDS = ("rose", "grew", "growing", "increase", "strength", "positive", "improved")
_NEG_WORDS = ("fell", "declin", "decreas", "pressure", "negative", "weaken", "cooling")


def _sentiment(text: str) -> str:
    low = (text or "").lower()
    pos = any(w in low for w in _POS_WORDS)
    neg = any(w in low for w in _NEG_WORDS)
    if pos and neg:
        return "mixed"
    if pos:
        return "positive"
    if neg:
        return "negative"
    return "neutral"


def check_consistency(bundle, briefing, decision_pkg, metric: str) -> CheckResult:
    figures = getattr(bundle, "figures", None)
    fig = figures.get(metric) if figures is not None else None
    delta = getattr(fig, "delta_pct", None) if fig is not None else None
    verdicts = []
    if delta is not None and briefing is not None and getattr(briefing, "headline", ""):
        headline_sent = _sentiment(briefing.headline)
        realised_sent = "positive" if delta > 0.5 else ("negative" if delta < -0.5 else "neutral")
        ok = headline_sent in ("neutral", "mixed") or realised_sent in ("neutral", "mixed") \
            or headline_sent == realised_sent
        verdicts.append(ItemVerdict(
            "headline vs realised delta", ok,
            "" if ok else f"headline reads {headline_sent} but {metric} moved {delta:+.1f}% ({realised_sent})"))
    # A risk and a recommendation must not claim opposite directions for the SAME metric.
    risks = [r for r in (getattr(bundle, "risks", None) or []) if getattr(r, "metric", None) == metric]
    recs = [r for r in (getattr(bundle, "recommendations_v2", None) or []) if getattr(r, "metric", None) == metric]
    if risks and recs:
        risk_sent = _sentiment(" ".join(getattr(r, "impact", "") for r in risks))
        rec_sent = _sentiment(" ".join(getattr(r, "rationale", "") for r in recs))
        ok = "mixed" in (risk_sent, rec_sent) or "neutral" in (risk_sent, rec_sent) or risk_sent != "positive" or rec_sent != "negative"
        # The only truly contradictory pairing: a risk describing DECLINE while a recommendation's
        # rationale for the SAME metric asserts continued POSITIVE growth with no caveat.
        contradiction = risk_sent == "negative" and rec_sent == "positive" and \
            "positive" in " ".join(getattr(r, "rationale", "") for r in recs).lower() and \
            "decline" not in " ".join(getattr(r, "rationale", "") for r in recs).lower()
        verdicts.append(ItemVerdict(
            "risk vs recommendation direction", not contradiction,
            "" if not contradiction else f"risk describes decline while recommendation rationale asserts growth for {metric}"))
    if not verdicts:
        return CheckResult("consistency", applicable=False)
    return CheckResult("consistency", verdicts)


# ── 7. Traceability ─────────────────────────────────────────────────────────────
def _lineage_complete(block: dict) -> bool:
    if not block:
        return False
    pm = block.get("primaryMetric", {}) or {}
    return bool(block.get("knowledgePack")) and bool(pm.get("kpiId")) and bool(block.get("domain"))


def check_traceability(bundle, decision_pkg, adapter) -> CheckResult:
    available = adapter is not None and getattr(adapter, "is_available", False)
    if not available:
        return CheckResult("traceability", applicable=False)
    verdicts = []
    if decision_pkg is not None and getattr(decision_pkg, "decision_enrichment", None):
        verdicts.append(ItemVerdict("decision.decision_enrichment",
                                    _lineage_complete(decision_pkg.decision_enrichment),
                                    "" if _lineage_complete(decision_pkg.decision_enrichment) else "incomplete lineage"))
    for r in (getattr(bundle, "risks", None) or []):
        bc = getattr(r, "business_context", None)
        if bc is not None:
            ok = _lineage_complete(bc)
            verdicts.append(ItemVerdict(f"risk[{r.title}].business_context", ok,
                                        "" if ok else "incomplete lineage"))
    for rec in (getattr(bundle, "recommendations_v2", None) or []):
        bc = getattr(rec, "business_context", None)
        if bc is not None:
            ok = _lineage_complete(bc)
            verdicts.append(ItemVerdict(f"rec[{rec.title}].business_context", ok,
                                        "" if ok else "incomplete lineage"))
    if not verdicts:
        # Adapter resolved confidently but nothing got enriched — worth flagging as its own signal,
        # not silently scored 1.0, since it means NOTHING in this run was traceable to the pack.
        return CheckResult("traceability", [ItemVerdict(
            "any enrichment produced", False,
            "adapter resolved but no risk/recommendation/decision enrichment fired")])
    return CheckResult("traceability", verdicts)


# ── 8-13. Phase 66B Business Plausibility checks ───────────────────────────────
# Each function below enumerates the applicable items itself (this module's established style —
# see checks 1-7 above) but determines PASS/FAIL for each item by calling the actual
# ``business_plausibility`` rule function — one rule implementation, reused by both the live
# pipeline's sanitizer and this offline audit, never reimplemented here.

def check_metric_ranges(bundle, adapter) -> CheckResult:
    """Ruleset 1 + 6: every figure with a resolvable range (authored or fallback) must fall
    inside it."""
    from business_plausibility.constraints import check_metric_ranges as _rule
    issues = _rule(bundle, adapter)
    flagged = {i.subject: i.message for i in issues}
    figures = getattr(bundle, "figures", None)
    registry = getattr(figures, "figures", None) if figures is not None else {}
    verdicts = []
    for metric, fig in (registry or {}).items():
        if getattr(fig, "value", None) is None:
            continue
        ok = metric not in flagged
        verdicts.append(ItemVerdict(metric, ok, flagged.get(metric, "")))
    return CheckResult("metric_ranges", verdicts, applicable=bool(verdicts))


def check_derived_kpis(bundle) -> CheckResult:
    """Ruleset 2: every derived (ratio/rate) figure must resolve to a real, finite number."""
    from business_plausibility.derived_kpi import check_derived_kpis as _rule
    issues = _rule(bundle)
    flagged = {i.subject: i.message for i in issues}
    figures = getattr(bundle, "figures", None)
    registry = getattr(figures, "figures", None) if figures is not None else {}
    verdicts = []
    for metric, fig in (registry or {}).items():
        if getattr(fig, "value", None) is None and getattr(fig, "delta_pct", None) is None:
            continue
        ok = metric not in flagged
        verdicts.append(ItemVerdict(metric, ok, flagged.get(metric, "")))
    return CheckResult("derived_kpis", verdicts, applicable=bool(verdicts))


def check_business_semantics(bundle, briefing, decision_pkg) -> CheckResult:
    """Ruleset 3: no narrative statement may jump from a metric to a conclusion it alone cannot
    support (curated overreach patterns — see ``business_plausibility.semantics``)."""
    from business_plausibility.semantics import collect_texts, check_business_semantics as _rule
    issues = _rule(bundle, briefing, decision_pkg)
    texts = collect_texts(bundle, briefing, decision_pkg)
    flagged_subjects = {i.subject for i in issues}
    verdicts = [ItemVerdict(subject, subject not in flagged_subjects,
                            next((i.message for i in issues if i.subject == subject), ""))
                for subject, _ in texts]
    return CheckResult("business_semantics", verdicts, applicable=bool(verdicts))


def check_causal_validity(bundle, briefing, decision_pkg, adapter) -> CheckResult:
    """v2.0 Task 3/4, Ruleset 8: two authored KPIs named together in narrative text must be an
    authored, business-valid relationship (the pack's own ``kpi_dependency_graph`` — see
    ``business_plausibility.causality``), not an invented cross-metric pairing."""
    from business_plausibility.causality import check_causal_validity as _rule
    from business_plausibility.semantics import collect_texts
    issues = _rule(bundle, briefing, decision_pkg, adapter)
    texts = collect_texts(bundle, briefing, decision_pkg)
    flagged_subjects = {i.subject for i in issues}
    verdicts = [ItemVerdict(subject, subject not in flagged_subjects,
                            next((i.message for i in issues if i.subject == subject), ""))
                for subject, _ in texts]
    return CheckResult("causal_validity", verdicts, applicable=bool(verdicts))


def check_executive_reasoning(bundle, adapter, metric: str, *, briefing=None,
                               decision_pkg=None) -> CheckResult:
    """Phase 69: every EBRE contradiction (Module 9) is a failing item — a contradiction is, by
    construction, always a defect, never a stylistic nitpick. Every EBRE insight scoring below the
    quality floor (Module 11) is also a failing item. Empty (``n/a``) when EBRE found neither a
    contradiction nor any insight to score — never fabricated."""
    from executive_business_reasoning import reason as _reason
    rb = _reason(bundle, adapter=adapter, briefing=briefing, decision_pkg=decision_pkg, metric=metric)
    verdicts = [ItemVerdict(c.kind, False, c.message) for c in rb.contradictions]
    for score in rb.insight_scores:
        verdicts.append(ItemVerdict(
            score.subject, not score.discarded,
            f"insight quality {score.total:.2f} is below the quality floor" if score.discarded else ""))
    return CheckResult("executive_reasoning", verdicts, applicable=bool(verdicts))


def check_forecast_plausibility(bundle, decision_pkg) -> CheckResult:
    """Ruleset 4: a large forecast must carry confidence, a scenario band, and a named driver."""
    from business_plausibility.forecast_plausibility import (
        LARGE_FORECAST_ABS_PCT,
        check_forecast_plausibility as _rule,
    )
    issues = _rule(bundle, decision_pkg)
    flagged = {i.subject: i.message for i in issues}
    figures = getattr(bundle, "figures", None)
    registry = getattr(figures, "figures", None) if figures is not None else {}
    verdicts = []
    for metric, fig in (registry or {}).items():
        growth = getattr(fig, "forecast_growth", None)
        if growth is None or abs(growth) < LARGE_FORECAST_ABS_PCT:
            continue
        ok = metric not in flagged
        verdicts.append(ItemVerdict(metric, ok, flagged.get(metric, "")))
    return CheckResult("forecast_plausibility", verdicts, applicable=bool(verdicts))


def check_duplicate_narrative(bundle, briefing) -> CheckResult:
    """Ruleset 5: no near-duplicate or circular statements across risks/recommendations/
    briefing priorities."""
    from business_plausibility.narrative_dedup import (
        collect_bullets,
        check_circular_reasoning,
        check_duplicate_narrative as _rule,
    )
    dup_issues = _rule(bundle, briefing)
    circ_issues = check_circular_reasoning(bundle)
    bullets = collect_bullets(bundle, briefing)
    dup_subjects = set()
    for i in dup_issues:
        dup_subjects.update(i.subject.split(" / "))
    verdicts = [ItemVerdict(subject, subject not in dup_subjects,
                            next((i.message for i in dup_issues if subject in i.subject.split(" / ")), ""))
                for subject, _ in bullets]
    for i in circ_issues:
        verdicts.append(ItemVerdict(i.subject, False, i.message))
    return CheckResult("narrative_duplication", verdicts, applicable=bool(verdicts))


def check_domain_constraints(bundle, adapter) -> CheckResult:
    """Ruleset 6, viewed as its own check: every figure that resolves to an AUTHORED (pack-
    defined) range must comply with it — i.e. exercises the pack's own configured constraint
    file specifically, as opposed to the generic fallback smell-test (``metric_ranges`` above).
    Applicable only when at least one figure actually has an authored range to check against —
    a domain with no authored-range coverage for its current figures is correctly ``n/a``, not a
    silent pass; a domain WITH coverage gets a real pass/fail count, not just its failures."""
    from business_plausibility.models import RULE_DOMAIN_CONSTRAINT
    from business_plausibility.constraints import find_authored_kpi, check_metric_ranges as _rule
    issues = {i.subject: i.message for i in _rule(bundle, adapter) if i.rule == RULE_DOMAIN_CONSTRAINT}
    figures = getattr(bundle, "figures", None)
    registry = getattr(figures, "figures", None) if figures is not None else {}
    verdicts = []
    for metric, fig in (registry or {}).items():
        if getattr(fig, "value", None) is None:
            continue
        kpi = find_authored_kpi(metric, adapter)
        if kpi is None or not getattr(kpi, "expected_range", ""):
            continue
        verdicts.append(ItemVerdict(metric, metric not in issues, issues.get(metric, "")))
    return CheckResult("domain_constraints", verdicts, applicable=bool(verdicts))


# ── 14-17. Phase 67A Executive Metric Intelligence checks ──────────────────────
# Same discipline as the Phase 66B checks above: each function enumerates applicable items itself
# but determines PASS/FAIL by calling the actual ``executive_metric_intelligence`` classifier/
# scorer — one classification implementation, reused by the live headline gate and this audit.

def check_headline_priority(ranking, metric: str, adapter, bundle=None) -> CheckResult:
    """Ruleset 1/5: the live headline (``metric``) must never be classified anything other than
    Business/Executive while a Business or Executive candidate exists anywhere in the ranking
    (Structural/Technical is the unconditional subset of this — see
    :mod:`executive_metric_intelligence.headline`). This is the standing regression tripwire for
    the whole phase — it replays the same gate the orchestrator already applies at
    headline-selection time, against whatever metric the run actually produced."""
    if ranking is None or not getattr(ranking, "profiles", None) or not metric:
        return CheckResult("headline_priority", applicable=False)
    from executive_metric_intelligence import classify_candidates
    from executive_metric_intelligence.models import PROTECTED
    classes = classify_candidates(ranking.profiles, adapter)
    headline_class = classes.get(metric)
    if headline_class is None:
        return CheckResult("headline_priority", applicable=False)
    if headline_class.metric_class in PROTECTED:
        return CheckResult("headline_priority",
                            [ItemVerdict(metric, True, f"class={headline_class.metric_class.value}")])
    better = [n for n, c in classes.items() if n != metric and c.metric_class in PROTECTED]
    ok = not better
    reason = "" if ok else f"class={headline_class.metric_class.value}; better candidates exist: {better}"
    return CheckResult("headline_priority", [ItemVerdict(metric, ok, reason)])


def check_metric_class(ranking, adapter) -> CheckResult:
    """Ruleset 1 internal-consistency tripwire: a candidate metric_intelligence itself flags
    ``headline_candidate`` (eligible to lead a fact — restricted to DERIVED_STRATEGIC/
    CURRENCY_ADDITIVE roles) must never classify Structural/Technical here. The two systems judge
    different things (statistical role vs. business hierarchy) but should never contradict on
    "this is/isn't a real business metric"."""
    if ranking is None or not getattr(ranking, "profiles", None):
        return CheckResult("metric_class", applicable=False)
    from executive_metric_intelligence import classify_candidates
    from executive_metric_intelligence.models import NON_PROMOTABLE
    classes = classify_candidates(ranking.profiles, adapter)
    verdicts = []
    for p in ranking.profiles:
        c = classes[p.name]
        if getattr(p, "headline_candidate", False):
            ok = c.metric_class not in NON_PROMOTABLE
            verdicts.append(ItemVerdict(
                p.name, ok,
                "" if ok else f"metric_intelligence headline_candidate but classified "
                              f"{c.metric_class.value}"))
    return CheckResult("metric_class", verdicts, applicable=bool(verdicts))


def check_business_importance(metric: str, ranking, adapter, bundle=None, decision_pkg=None) -> CheckResult:
    """Ruleset 3/7 discipline: the headline metric's Business Importance Score must be a
    well-formed 0-100 breakdown with itemized reasons — never a bare percentage."""
    if ranking is None or not metric:
        return CheckResult("business_importance", applicable=False)
    profile = ranking.profile(metric)
    from executive_metric_intelligence import score_business_importance
    breakdown = score_business_importance(metric, profile, adapter, bundle, decision_pkg)
    ok = 0.0 <= breakdown.score <= 100.0 and len(breakdown.reasons) >= 7
    reason = "" if ok else f"score={breakdown.score}, {len(breakdown.reasons)} reasons (need 7)"
    return CheckResult("business_importance", [ItemVerdict(metric, ok, reason)])


def check_structural_metric_usage(bundle, ranking, adapter) -> CheckResult:
    """Ruleset 6: never surface a live forecast for a Structural/Technical metric (Record Count,
    row IDs…) — there is currently no code path for an explicit user request to override this
    (verified by direct inspection of ``studio_session/orchestrator.py`` before writing this
    check), so every forecasted Structural/Technical figure is a genuine finding, not a false
    positive against an unimplemented override."""
    figures = getattr(bundle, "figures", None)
    registry = getattr(figures, "figures", None) if figures is not None else {}
    if not registry:
        return CheckResult("structural_metric_usage", applicable=False)
    from executive_metric_intelligence import classify_metric
    profiles_by_name = {p.name: p for p in (getattr(ranking, "profiles", None) or [])}
    verdicts = []
    for metric, fig in registry.items():
        if getattr(fig, "forecast_growth", None) is None:
            continue
        c = classify_metric(metric, profiles_by_name.get(metric), adapter)
        ok = c.metric_class.value not in ("structural", "technical")
        verdicts.append(ItemVerdict(metric, ok,
                                    "" if ok else f"forecasted metric classified {c.metric_class.value}"))
    return CheckResult("structural_metric_usage", verdicts, applicable=bool(verdicts))


# ── 18-23. v1.2 Business Analytics Refinement checks ───────────────────────────
# Same discipline: each check calls the actual rule implementation added this phase
# (evidence_language / domain_language / forecast_confidence / prompt_alignment /
# executive_metric_intelligence / decision_intelligence.explainability) rather than
# re-deriving business judgment here.

_BANNED_JARGON = ("build a new growth engine", "growth engine")


def check_recommendation_domain(bundle, resolved_domain: str | None) -> CheckResult:
    """v1.2 Task 2/9: every recommendation is traceable to its own metric, and no domain gets
    generic tech-jargon ("growth engine") that isn't its own detected vocabulary."""
    recs = list(getattr(bundle, "recommendations_v2", None) or [])
    if not recs:
        return CheckResult("recommendation_domain", applicable=False)
    verdicts = []
    for r in recs:
        text = f"{getattr(r, 'action', '')} {getattr(r, 'rationale', '')}".lower()
        metric = (getattr(r, "metric", "") or "").lower()
        has_jargon = any(j in text for j in _BANNED_JARGON) and (resolved_domain or "") != "saas"
        traceable = bool(metric) and metric in text
        ok = traceable and not has_jargon
        reason = "" if ok else (
            f"generic jargon ('growth engine') used for domain '{resolved_domain}'" if has_jargon
            else "recommendation is not traceable to its own metric")
        verdicts.append(ItemVerdict(getattr(r, "title", ""), ok, reason))
    return CheckResult("recommendation_domain", verdicts, applicable=bool(verdicts))


def check_prompt_dataset_alignment(measure_names: list[str]) -> CheckResult:
    """v1.2 Task 5/9: ``studio_semantic.validate_prompt_alignment`` must neither false-positive
    (flag a concept that IS present) nor false-negative (miss a concept genuinely absent) for
    this dataset's real measure vocabulary."""
    if not measure_names:
        return CheckResult("prompt_dataset_alignment", applicable=False)
    from studio_semantic import validate_prompt_alignment
    verdicts = []
    existing = measure_names[0]
    notice_pos = validate_prompt_alignment(f"show me {existing}", measure_names)
    verdicts.append(ItemVerdict(
        f"aligned prompt ('{existing}')", notice_pos is None,
        "" if notice_pos is None else "false positive: flagged a metric that IS present"))
    from communication_planner.planner import _FOCUS_SYNONYMS
    measure_words = {w for n in measure_names for w in n.lower().split()}
    absent_concept = next(
        (k for k in _FOCUS_SYNONYMS if k not in ("region", "category", "channel", "supply chain")
         and not ({k, *_FOCUS_SYNONYMS[k]} & measure_words)), None)
    if absent_concept:
        notice_neg = validate_prompt_alignment(f"show me a {absent_concept} dashboard", measure_names)
        ok = notice_neg is not None
        verdicts.append(ItemVerdict(
            f"misaligned prompt ('{absent_concept}')", ok,
            "" if ok else "false negative: did not flag an absent concept"))
    return CheckResult("prompt_dataset_alignment", verdicts, applicable=bool(verdicts))


def check_forecast_explanation(forecasts: dict) -> CheckResult:
    """v1.2 Task 3/9: every renderable forecast is classified Strategic/Exploratory per
    ``dashboard_intelligence.forecast_confidence.classify_forecast_type``'s own contract — a
    large (>25%) or low-reliability move must carry itemized missing-evidence, and a Strategic
    label must be backed by real reliability (regression tripwire on the Task 3 contract)."""
    from dashboard_intelligence.forecast_confidence import (
        _LARGE_MOVE_PCT, classify_forecast_type, forecast_why,
    )
    renderable = [fc for fc in (forecasts or {}).values() if getattr(fc, "renderable", False)]
    if not renderable:
        return CheckResult("forecast_explanation", applicable=False)
    verdicts = []
    for fc in renderable:
        ftype = classify_forecast_type(fc)
        why = forecast_why(fc)
        large_move = fc.projected_growth_pct is not None and abs(fc.projected_growth_pct) > _LARGE_MOVE_PCT
        if ftype == "exploratory":
            ok = bool(why.get("missingEvidence"))
            reason = "" if ok else "labeled exploratory but no missing-evidence reason given"
        else:
            ok = fc.quality_label == "high" or not large_move
            reason = "" if ok else f"labeled strategic but move is {fc.projected_growth_pct:.0f}% at '{fc.quality_label}' reliability"
        verdicts.append(ItemVerdict(fc.measure, ok, reason))
    return CheckResult("forecast_explanation", verdicts, applicable=bool(verdicts))


def check_business_language(narrative_authority) -> CheckResult:
    """v1.2 Task 1/7/9: the published headline/executive-position must not assert an
    inferential business-capability claim (capability/productivity/leadership/…) on a
    low-evidence archetype, and the canonical decision must not carry generic 'growth engine'
    jargon — both regression tripwires on the Task 1/2 fixes."""
    if narrative_authority is None:
        return CheckResult("business_language", applicable=False)
    from executive_narrative.evidence_language import needs_downgrade
    headline = getattr(narrative_authority, "headline", "") or ""
    position = getattr(narrative_authority, "executive_position", "") or ""
    archetype = getattr(narrative_authority, "archetype", None)
    decision = getattr(narrative_authority, "decision", None)
    option_a = (getattr(decision, "option_a", "") if decision else "") or ""
    verdicts = []
    for label, text in (("headline", headline), ("executivePosition", position)):
        v = needs_downgrade(archetype, text)
        ok = not v.downgraded
        verdicts.append(ItemVerdict(
            label, ok, "" if ok else f"'{v.flagged_term}' asserted without evidence in {label}"))
    jargon_ok = "growth engine" not in option_a.lower()
    verdicts.append(ItemVerdict(
        "decision.optionA", jargon_ok,
        "" if jargon_ok else "generic 'growth engine' jargon not replaced with domain language"))
    return CheckResult("business_language", verdicts, applicable=bool(verdicts))


def check_structural_metric_visibility(bundle, ranking, adapter) -> CheckResult:
    """v1.2 Task 6/9: every figure the classifier calls Structural/Technical must also be
    excluded by the dashboard KPI-row filter (``section_planner._is_structural_or_technical``)
    — catches drift between the profile-aware classifier (vanity-count demotion) and the
    name-pattern-only filter the dashboard actually runs."""
    figures = getattr(bundle, "figures", None)
    registry = getattr(figures, "figures", None) if figures is not None else {}
    if not registry:
        return CheckResult("structural_metric_visibility", applicable=False)
    from executive_metric_intelligence import MetricClass, classify_metric
    from dashboard_intelligence.section_planner import _is_structural_or_technical
    profiles_by_name = {p.name: p for p in (getattr(ranking, "profiles", None) or [])}
    verdicts = []
    for metric in registry:
        c = classify_metric(metric, profiles_by_name.get(metric), adapter)
        if c.metric_class not in (MetricClass.STRUCTURAL, MetricClass.TECHNICAL):
            continue
        excluded = _is_structural_or_technical(metric)
        verdicts.append(ItemVerdict(
            metric, excluded,
            "" if excluded else f"classified {c.metric_class.value} but the dashboard KPI-row "
                                 f"filter would still admit it"))
    return CheckResult("structural_metric_visibility", verdicts, applicable=bool(verdicts))


def check_executive_evidence_chain(decision_pkg) -> CheckResult:
    """v1.2 Task 8/9: every executive recommendation exposes what/why/evidence/confidence
    (with breakdown)/business-impact/action/expected-outcome/risk/data-limitations/missing-
    evidence — no recommendation without a complete evidence chain."""
    if decision_pkg is None:
        return CheckResult("executive_evidence_chain", applicable=False)
    from decision_intelligence.explainability import explainability_card
    card = explainability_card(decision_pkg)
    required = ("whatHappened", "why", "evidence", "confidence", "businessImpact",
                "recommendedAction", "expectedOutcome", "risk", "dataLimitations", "missingEvidence")
    verdicts = []
    for key in required:
        val = card.get(key)
        present = (val not in (None, "")) or isinstance(val, list)
        verdicts.append(ItemVerdict(key, present, "" if present else f"{key} missing from the explainability card"))
    conf = card.get("confidence") or {}
    conf_ok = bool(conf.get("label")) and isinstance(conf.get("evidenceStrength"), list) \
        and isinstance(conf.get("howToImprove"), list)
    verdicts.append(ItemVerdict(
        "confidence breakdown", conf_ok,
        "" if conf_ok else "confidence explanation missing level/evidenceStrength/howToImprove"))
    return CheckResult("executive_evidence_chain", verdicts, applicable=bool(verdicts))


ALL_CHECK_NAMES = [
    "driver_quality", "recommendation_quality", "risk_quality", "forecast_quality",
    "narrative_completeness", "consistency", "traceability",
    "metric_ranges", "derived_kpis", "business_semantics", "forecast_plausibility",
    "narrative_duplication", "domain_constraints",
    "headline_priority", "metric_class", "business_importance", "structural_metric_usage",
    "recommendation_domain", "prompt_dataset_alignment", "forecast_explanation",
    "business_language", "structural_metric_visibility", "executive_evidence_chain",
    "causal_validity", "executive_reasoning",
]
