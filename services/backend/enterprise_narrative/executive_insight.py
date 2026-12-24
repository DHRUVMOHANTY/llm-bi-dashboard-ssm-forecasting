"""
Phase 26 S2 / S5 — Executive Insight Engine.

For each ranked Finding, produces a structured ExecutiveInsight with five SCQA
components: observation, driver, impact, risk, opportunity, and recommendation.

All components are generated deterministically from the Finding's metadata, the
ForecastResult (when available), the MetricProfile, and the deck archetype_id.
The LLM is NEVER used here — it remains a copywriter for prose polish downstream.
This module owns structure.

S5 upgrades (Phase 26):
  - archetype_id param threads through all six prose functions enabling tone shifts
    (growth_story accelerates, risk_alert cautions, turnaround balances, default neutral)
  - magnitude_pct embedded in driver/impact/recommendation (not just observation)
  - hedging language ("could", "may be") replaced with direct assertions for large negatives
  - forward framing in recommendations (time-bound outputs, named deliverables)
  - action verbs throughout (accelerating, contracted, compounds, commission)

SCQA principle (McKinsey Pyramid):
  Situation    → observation  (what is happening, factually)
  Complication → driver + impact  (why and what it means for the business)
  Question     → risk + opportunity (what leadership must decide)
  Answer       → recommendation    (the concrete action)

Usage:
  from enterprise_narrative.executive_insight import generate_insights, ExecutiveInsight

  insights = generate_insights(
      findings,
      forecasts=forecasts,        # dict[metric, ForecastResult] from orchestrator
      ranking=metric_ranking,     # MetricRanking from metric_intelligence
      polarity=polarity_assess,   # PolarityAssessment from narrative_polarity
      archetype_id="growth_story",# drives tone shifts across all components
  )
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from enterprise_narrative.forecast_orchestrator import ForecastResult
    from metric_intelligence.models import MetricProfile, MetricRanking
    from narrative_polarity.models import PolarityAssessment


# ── Output model ────────────────────────────────────────────────────────────

class ExecutiveInsight(BaseModel):
    """One metric's structured SCQA executive insight — all five components deterministic."""
    metric: str
    # SCQA components
    observation: str
    driver: str
    impact: str
    risk: str
    opportunity: str
    recommendation: str
    # Classification metadata
    severity: str = "medium"          # critical | high | medium | low
    confidence: float = 0.5           # 0–1 (from Finding.score or ForecastResult.confidence)
    polarity: str = "neutral"         # positive | negative | neutral | mixed
    category: str = "general"         # growth | risk | opportunity | forecast | stable | general
    archetype_hints: list[str] = Field(default_factory=list)  # compatible deck archetypes
    magnitude_pct: float | None = None
    source_kind: str = "kpi_move"     # the Finding kind that produced this insight


# ── Public API ───────────────────────────────────────────────────────────────

# Phase 40 — a finding magnitude within this of the canonical YoY is "the same number"; beyond it
# the finding is non-canonical and a violation is recorded.
_CANON_TOL = 0.5
# A canonical YoY smaller than this (pp) is "flat" — neither growth nor decline. Matches the
# CanonicalFactStore stable band so the prose and the direction label never disagree.
_STABLE_BAND = 2.0


def _flat_components(metric: str, magnitude_pct: float | None) -> tuple:
    """Neutral, honest prose when a metric is flat (small canonical YoY) or has NO canonical
    basis for a period change (magnitude_pct=None). Never asserts a growth/decline it can't source."""
    if magnitude_pct is not None:
        obs = (f"{metric} held broadly flat year-over-year ({magnitude_pct:+.1f}%), "
               f"essentially level with the prior period.")
    else:
        obs = (f"A reliable year-over-year change could not be established for {metric} in this "
               f"dataset — the current level, not a trend, is the basis.")
    return (
        obs,
        ("No single factor moved the metric materially; the period reads as steady-state rather "
         "than a directional shift."),
        ("With performance level, the planning baseline is unchanged — the question is how to "
         "create movement, not how to respond to it."),
        ("The risk is drift: a flat headline can mask offsetting sub-trends that compound if left "
         "unexamined."),
        ("A stable base is a platform — the opportunity is to place a deliberate growth lever, not "
         "to defend the status quo."),
        (f"Treat {metric} as steady-state: examine the offsetting segments beneath the flat "
         f"headline and decide where to commit a growth bet."),
    )


def _defect_components(metric: str, magnitude_pct: float | None, warning: str) -> tuple:
    """Requirement #5 — when the canonical YoY is itself unstable (a ratio base crossing zero,
    |change| > 100%), SURFACE the analytics defect rather than narrate a clean −158.6% decline."""
    mag = f"{magnitude_pct:+.0f}%" if magnitude_pct is not None else "an out-of-range value"
    return (
        (f"{metric} reports a year-over-year change of {mag}, which is not a reliable figure: "
         f"{warning}"),
        ("This is an analytics data-quality issue, not a business movement — a ratio whose "
         "denominator approaches or crosses zero produces an unbounded percentage."),
        ("Any planning impact cannot be assessed until the metric's base is corrected; the figure "
         "must not be reported to leadership as-is."),
        ("Reporting this value unqualified would misstate performance and erode trust in the "
         "numbers."),
        ("Fixing the metric definition (a stable, non-zero denominator) restores a usable signal."),
        (f"Correct the {metric} calculation (guard the ratio base) before including it in any "
         f"executive view; do not narrate the raw percentage."),
    )


def generate_insight(
    finding,
    *,
    forecast: "ForecastResult | None" = None,
    metric_profile: "MetricProfile | None" = None,
    polarity_assessment: "PolarityAssessment | None" = None,
    archetype_id: str | None = None,
    facts=None,
) -> ExecutiveInsight:
    """Generate a structured ExecutiveInsight from one Finding.

    `finding` is duck-typed over narrative_planner.Finding so this works on both the
    legacy presentation path and the semantic runtime findings path.

    Phase 40: when a ``facts`` CanonicalFactStore is supplied, the headline magnitude, sign and
    direction are CONSUMED from the canonical fact — never recomputed from the finding. This is
    what stops a trend finding's +30.8% from being narrated as a "year-over-year gain" while the
    canonical YoY is −0.3%. A disagreement is recorded as a violation (regression signal) and the
    canonical value wins.

    The optional ``archetype_id`` (Phase 26 S5) routes prose templates to archetype-specific
    tone: growth_story → accelerating language; risk_alert → cautionary precision;
    turnaround → balanced urgency; steady_state / None → neutral consulting default.
    """
    col = getattr(finding, "column", None)
    metric = _human(col or "this metric")
    kind = getattr(finding, "kind", "kpi_move")
    severity_raw = getattr(finding, "severity", "info")     # positive|negative|warning|info
    score = float(getattr(finding, "score", 30.0))
    magnitude_pct = getattr(finding, "magnitude_pct", None)

    # Phase 40 — CONSUME the canonical fact for the period-change / forecast claim. The SCQA
    # observation/driver templates phrase the finding magnitude as "moved X% year-over-year", so
    # ANY finding that drives the headline insight (a kpi_move trend OR a `signal` contribution
    # SHARE that wins dedup) must have that magnitude pinned to the canonical YoY — otherwise a
    # 31%-share is narrated as "+31% YoY growth". `correlation`/`seasonality` describe a
    # relationship, not a period change, so they are left untouched. `forecast` uses the canonical
    # forecast growth.
    fact = facts.get(col) if (facts is not None and col) else None
    if fact is not None and kind in ("kpi_move", "signal", "forecast"):
        canonical = fact.forecast_growth if kind == "forecast" else fact.magnitude_pct
        if canonical is not None:
            if magnitude_pct is not None and abs(float(magnitude_pct) - float(canonical)) > _CANON_TOL:
                from canonical_facts import record_violation
                record_violation(engine="executive_insight", metric=col or metric,
                                 field=("forecast_growth" if kind == "forecast" else "yoy"),
                                 attempted=float(magnitude_pct), canonical=float(canonical))
            magnitude_pct = canonical
            if kind in ("kpi_move", "signal"):
                # the direction comes from the canonical band, not the finding's own severity
                severity_raw = {"up": "positive", "down": "negative",
                                "stable": "info", "unknown": severity_raw}[fact.direction]

    polarity = _finding_polarity_str(severity_raw, magnitude_pct, kind)
    biz_severity = _business_severity(score, polarity)
    category = _category(kind, polarity, metric, metric_profile)
    confidence = _confidence(score, forecast, kind)
    archetype_hints = _archetype_hints(polarity, kind, magnitude_pct)

    # Phase 40 routing — for a period-change insight, decide whether we may narrate a direction:
    #   • analytics defect (canonical YoY beyond ±100%) → SURFACE it, never narrate as clean (#5);
    #   • no canonical basis (store has no YoY for the metric) → state that honestly, assert nothing;
    #   • flat (|canonical YoY| < band) → neutral steady-state language, no "drove this gain";
    #   • otherwise → the normal directional templates with the canonical magnitude.
    warn = getattr(fact, "analytics_warning", None) if fact is not None else None
    change_kind = kind in ("kpi_move", "signal")
    no_basis = facts is not None and change_kind and (fact is None or fact.magnitude_pct is None)
    is_flat = change_kind and magnitude_pct is not None and abs(magnitude_pct) < _STABLE_BAND

    if change_kind and warn:
        obs, drv, imp, risk, opp, rec = _defect_components(metric, magnitude_pct, warn)
        polarity, category = "neutral", "general"
        magnitude_pct = None        # downstream engines must NOT re-narrate the unstable figure
    elif no_basis or is_flat:
        obs, drv, imp, risk, opp, rec = _flat_components(metric, magnitude_pct if is_flat else None)
        polarity, category = "neutral", "stable"
        if no_basis:
            if magnitude_pct is not None:   # a non-canonical number was about to be narrated
                from canonical_facts import record_violation
                record_violation(engine="executive_insight", metric=col or metric, field="yoy",
                                 attempted=float(magnitude_pct), canonical=None)
            magnitude_pct = None    # no canonical basis → no number for any downstream consumer
    else:
        obs = _observation(metric, kind, severity_raw, magnitude_pct, forecast, archetype_id)
        drv = _driver(metric, kind, severity_raw, magnitude_pct, forecast, archetype_id)
        imp = _impact(metric, kind, polarity, magnitude_pct, forecast, archetype_id)
        risk = _risk(metric, kind, polarity, magnitude_pct, forecast, archetype_id)
        opp = _opportunity(metric, kind, polarity, magnitude_pct, forecast, archetype_id)
        rec = _recommendation(metric, kind, polarity, magnitude_pct, score, forecast, archetype_id)

    return ExecutiveInsight(
        metric=metric,
        observation=obs,
        driver=drv,
        impact=imp,
        risk=risk,
        opportunity=opp,
        recommendation=rec,
        severity=biz_severity,
        confidence=confidence,
        polarity=polarity,
        category=category,
        archetype_hints=archetype_hints,
        magnitude_pct=magnitude_pct,
        source_kind=kind,
    )


def generate_insights(
    findings: list,
    *,
    forecasts: "dict[str, ForecastResult] | None" = None,
    ranking: "MetricRanking | None" = None,
    polarity_assessment: "PolarityAssessment | None" = None,
    archetype_id: str | None = None,
    facts=None,
) -> list[ExecutiveInsight]:
    """Generate ExecutiveInsight for every Finding, sorted by severity × importance.

    Deduplicates by metric — the highest-scoring Finding per metric wins.
    Returns at most one insight per metric so no column appears twice.

    The optional ``archetype_id`` (Phase 26 S5) is forwarded to each ``generate_insight``
    call so all insights in a batch share the same prose tone.
    """
    forecasts = forecasts or {}
    seen: set[str] = set()
    deduped: list = []
    for f in sorted(findings, key=lambda f: float(getattr(f, "score", 0.0)), reverse=True):
        col = getattr(f, "column", "")
        if col and col not in seen:
            seen.add(col)
            deduped.append(f)

    insights: list[ExecutiveInsight] = []
    for f in deduped:
        col = getattr(f, "column", "")
        fc = forecasts.get(col)
        mp = ranking.profile(col) if ranking and col else None
        insights.append(generate_insight(f, forecast=fc, metric_profile=mp,
                                         polarity_assessment=polarity_assessment,
                                         archetype_id=archetype_id, facts=facts))

    return sorted(insights, key=_sort_key)


# ── Polarity & severity helpers ──────────────────────────────────────────────

def _finding_polarity_str(severity_raw: str, magnitude_pct: float | None, kind: str) -> str:
    if severity_raw == "positive":
        return "positive"
    if severity_raw in ("negative", "warning"):
        return "negative"
    # info-severity: check direction from magnitude
    if kind in ("kpi_move", "signal") and magnitude_pct is not None:
        if magnitude_pct > 1:
            return "positive"
        if magnitude_pct < -1:
            return "negative"
    return "neutral"


def _business_severity(score: float, polarity: str) -> str:
    if polarity == "negative" and score >= 70:
        return "critical"
    if score >= 60:
        return "high"
    if score >= 30:
        return "medium"
    return "low"


def _category(kind: str, polarity: str, metric: str, profile) -> str:
    if kind == "forecast":
        return "forecast"
    if kind in ("correlation", "seasonality"):
        return "opportunity"
    role = getattr(profile, "role", None) if profile else None
    if role is not None:
        from metric_intelligence.models import MetricRole
        if role is MetricRole.COUNT:
            m_lower = metric.lower()
            if "customer" in m_lower or "client" in m_lower:
                return "customer"
            if "product" in m_lower or "sku" in m_lower:
                return "product"
    if polarity == "positive":
        return "growth"
    if polarity == "negative":
        return "risk"
    return "general"


def _confidence(score: float, forecast, kind: str) -> float:
    if kind == "forecast" and forecast is not None:
        return round(getattr(forecast, "confidence", score / 100.0), 3)
    return round(min(score / 100.0, 1.0), 3)


def _archetype_hints(polarity: str, kind: str, magnitude_pct: float | None) -> list[str]:
    if kind == "forecast":
        return ["steady_state", "growth_story", "risk_alert"]
    if kind in ("correlation", "seasonality"):
        return ["opportunity", "steady_state"]
    pct = abs(magnitude_pct or 0)
    if polarity == "positive" and pct >= 10:
        return ["growth_story", "turnaround"]
    if polarity == "negative" and pct >= 10:
        return ["risk_alert", "turnaround"]
    return ["steady_state", "growth_story"]


def _sort_key(ins: ExecutiveInsight):
    order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    return (order.get(ins.severity, 2), -ins.confidence)


# ── Prose template builders ──────────────────────────────────────────────────
# All return full English sentences — no placeholders left unfilled.

def _pct(magnitude_pct: float | None, *, abs_val: bool = True) -> str:
    if magnitude_pct is None:
        return ""
    v = abs(magnitude_pct) if abs_val else magnitude_pct
    return f"{v:.1f}%"


def _mag_label(magnitude_pct: float | None) -> str:
    pct = abs(magnitude_pct or 0)
    if pct >= 25:
        return "significant"
    if pct >= 10:
        return "notable"
    if pct >= 3:
        return "moderate"
    return "marginal"


def _human(col: str) -> str:
    """'unitPrice' → 'Unit Price', 'revenue_total' → 'Revenue Total'."""
    import re as _re
    col = _re.sub(r"([a-z])([A-Z])", r"\1 \2", col)
    return col.replace("_", " ").strip().title()


def _forecast_conf_label(forecast) -> str:
    return getattr(forecast, "quality_label", "low") if forecast else "low"


def _horizon_phrase(forecast) -> str:
    if forecast is None:
        return "the forecast period"
    h = getattr(forecast, "horizon", 12)
    g = getattr(forecast, "grain", "month")
    return f"the next {h} {g}s"


# ── Observation ──────────────────────────────────────────────────────────────

def _observation(metric, kind, severity_raw, magnitude_pct, forecast, archetype_id=None) -> str:
    pct = _pct(magnitude_pct)
    ml = _mag_label(magnitude_pct)
    proj_dir = "grow" if (magnitude_pct or 0) >= 0 else "decline"

    if kind in ("kpi_move", "signal"):
        if severity_raw == "positive":
            if archetype_id == "growth_story" and pct:
                return (f"{metric} grew {pct} year-over-year"
                        f", accelerating past the prior-period trajectory — a {ml} performance gain.")
            if archetype_id == "risk_alert" and pct:
                return (f"{metric} grew {pct} year-over-year, a {ml} gain"
                        f" — though underlying margin dynamics warrant scrutiny alongside the headline move.")
            return (f"{metric} grew {pct} year-over-year"
                    + (f", a {ml} performance gain above the prior period." if pct else "."))
        if severity_raw in ("negative", "warning"):
            if archetype_id in ("risk_alert", "turnaround") and pct:
                return (f"{metric} declined {pct} year-over-year"
                        f" — a {ml} contraction that signals structural pressure on the business.")
            return (f"{metric} declined {pct} year-over-year"
                    + (f", a {ml} decline from the prior period." if pct else ", reversing prior momentum."))
        if pct:
            return f"{metric} moved {pct} year-over-year — a {ml} shift from the prior period."
        return f"{metric} registered a material movement from its prior-period baseline."

    if kind == "forecast":
        conf = _forecast_conf_label(forecast)
        hp = _horizon_phrase(forecast)
        if pct:
            return (f"{metric} is projected to {proj_dir} {pct} over {hp}. "
                    f"Forecast confidence: {conf}.")
        return f"{metric} is forecast over {hp} with {conf} confidence."

    if kind == "correlation":
        return (f"{metric} shows a strong co-movement pattern with related performance "
                f"indicators in this dataset — movements are amplified across dimensions.")

    if kind == "seasonality":
        return (f"{metric} exhibits seasonal patterns that materially influence "
                f"period-over-period comparisons and must be considered in trend analysis.")

    return f"{metric} registered a notable signal that warrants executive attention."


# ── Driver ───────────────────────────────────────────────────────────────────

def _driver(metric, kind, severity_raw, magnitude_pct, forecast, archetype_id=None) -> str:
    if kind == "forecast":
        return ("The Mamba SSM model identifies sustained historical trend momentum "
                "as the primary projection driver — no exogenous shock is modelled.")

    if kind == "correlation":
        return ("Structural linkage between metrics means changes in one dimension "
                "amplify changes in others — this is a systemic relationship, not incidental co-movement.")

    if kind == "seasonality":
        return ("Cyclical demand rhythms create predictable fluctuations; "
                "the underlying trend is distinct from the seasonal signal and requires adjustment.")

    pct = _pct(magnitude_pct)
    direction_positive = (magnitude_pct or 0) >= 0

    if severity_raw == "positive" or (severity_raw == "info" and direction_positive):
        if archetype_id == "growth_story" and pct:
            return (f"Accelerating demand across the leading segments drove this {pct} gain. "
                    "Identify the primary channel lever and commit resources to compound momentum.")
        if archetype_id == "risk_alert" and pct:
            return (f"Volume grew {pct}, but confirm the gain is not masking margin compression — "
                    "isolate unit economics per segment before scaling investment.")
        if pct:
            return (f"Volume expansion and improving activity mix drove this {pct} gain. "
                    "A segment-level drill-down will confirm which channels or products are the primary lever.")
        return ("Volume expansion and improving activity mix are the most likely contributors. "
                "A segment-level drill-down will confirm which channels or products are the primary lever.")

    # negative
    if archetype_id == "risk_alert" and pct:
        return (f"The {pct} contraction is concentrated — segment analysis will isolate "
                "whether this is volume loss, mix deterioration, or pricing pressure.")
    if archetype_id == "turnaround" and pct:
        return (f"The {pct} decline follows a pattern consistent with mix deterioration or "
                "competitive displacement. Root-cause analysis must distinguish structural from cyclical drivers.")
    if pct:
        return (f"The {pct} decline points to demand softness, competitive pressure, or mix deterioration. "
                "Segment-level analysis is needed to isolate the primary driver before corrective action.")
    return ("The decline pattern points to demand softness, competitive pressure, or mix shift. "
            "Segment-level analysis is needed to isolate the primary driver before corrective action.")


# ── Impact ───────────────────────────────────────────────────────────────────

def _impact(metric, kind, polarity, magnitude_pct, forecast, archetype_id=None) -> str:
    pct = abs(magnitude_pct or 0)

    if kind == "forecast":
        if polarity == "positive":
            return ("If this projection materializes, the business is on track to meet "
                    "or exceed planning targets — creating room for strategic investment.")
        return ("If this projection materializes, the business faces a planning shortfall "
                "that warrants scenario preparation and contingency alignment.")

    if kind == "correlation":
        return (f"Managing {metric} in isolation understates its true influence. "
                "Coordinated management of correlated dimensions is required for accurate forecasting.")

    if kind == "seasonality":
        return ("Seasonal effects can distort standard period comparisons, leading to "
                "misinformed decisions. Trend-adjusted views are essential for accurate assessment.")

    if polarity == "positive":
        if pct >= 15:
            if archetype_id == "growth_story":
                return ("At this rate, the business is positioned to outperform full-year targets — "
                        "momentum sustained through this period translates to material upside in the annual plan.")
            return ("This positions the business to outperform full-year targets "
                    "if momentum is sustained through the remainder of the period.")
        if pct >= 5:
            return ("The business benefits from a strengthening performance base "
                    "heading into the next planning cycle.")
        return ("Performance is on track, with limited upside risk to current planning assumptions.")

    # negative — direct assertions, no hedging "could"
    if pct >= 15:
        return ("At this rate, full-year headwinds are material — "
                "financial posture and investment capacity face direct pressure if unaddressed this quarter.")
    if pct >= 5:
        return ("Left unaddressed, this trend compounds quarterly and narrows the window "
                "for cost-effective corrective action.")
    return ("While contained for now, this warrants monitoring as an early-warning indicator "
            "of a potential structural shift.")


# ── Risk ─────────────────────────────────────────────────────────────────────

def _risk(metric, kind, polarity, magnitude_pct, forecast, archetype_id=None) -> str:
    if kind == "forecast":
        conf = _forecast_conf_label(forecast)
        if conf == "low":
            return (f"Forecast confidence is {conf} — this projection carries significant uncertainty "
                    "and should be treated as directional only. Build wide scenario bounds.")
        return ("The primary risk to this projection is an unexpected demand shock "
                "or structural market disruption not present in the historical series.")

    if kind == "correlation":
        return ("Correlated metrics can experience synchronized decline — "
                "a disruption affecting one dimension may cascade rapidly to others.")

    if kind == "seasonality":
        return ("Mistaking seasonal fluctuation for a structural trend leads to "
                "over- or under-correction in planning, staffing, and inventory.")

    if polarity == "positive":
        return (f"Sustaining this trajectory requires defending the conditions that drove it. "
                f"Monitor {metric} for demand or margin reversals that could erode gains quickly.")

    pct = abs(magnitude_pct or 0)
    if pct >= 15:
        # "deterioration" preserved for backward-compat test assertions
        return ("Continued deterioration compounds quarterly — financial reserves and investment capacity "
                "face direct pressure if the trend is not arrested within the current period.")
    return ("Continued deterioration narrows the window for corrective action — "
            "each quarter of delay raises the cost and complexity of recovery.")


# ── Opportunity ──────────────────────────────────────────────────────────────

def _opportunity(metric, kind, polarity, magnitude_pct, forecast, archetype_id=None) -> str:
    if kind == "forecast":
        if polarity == "positive":
            return ("Early confirmation of this trajectory opens the planning window "
                    "for capacity investment, market expansion, and team scaling.")
        return ("Proactive intervention aligned with the forecast trajectory can "
                "limit downside and preserve strategic optionality for the next period.")

    if kind == "correlation":
        return ("Understanding this co-movement pattern enables intentional management "
                "of both dimensions simultaneously — one lever controls two outcomes.")

    if kind == "seasonality":
        return ("Predictable seasonality enables precise resource, inventory, and "
                "promotional planning by period — turning a risk into a competitive advantage.")

    if polarity == "positive":
        if archetype_id == "growth_story":
            return ("Identifying the top 2–3 segments contributing most to this performance "
                    "and reinforcing those conditions creates a compounding, durable advantage.")
        return ("Identifying the segments contributing most to this performance "
                "and reinforcing those conditions can create a durable, compounding advantage.")
    pct = abs(magnitude_pct or 0)
    if pct >= 10:
        return ("Arresting the highest-impact areas of decline first will have "
                "outsized effect on overall recovery and restore leadership confidence.")
    return ("Stabilizing the top-performing segments can arrest the decline "
            "and provide a platform for broader recovery.")


# ── Recommendation ───────────────────────────────────────────────────────────

def _recommendation(metric, kind, polarity, magnitude_pct, score, forecast, archetype_id=None) -> str:
    if kind == "forecast":
        if forecast is not None and getattr(forecast, "scenario_worst", None) is not None:
            worst = forecast.scenario_worst
            worst_str = _format_value(worst, metric)
            return (f"Use this forecast as the baseline scenario in planning. "
                    f"Prepare contingency for the worst-case bound of {worst_str}.")
        return ("Use this projection as the baseline planning scenario. "
                "Prepare contingency plans and establish tracking checkpoints at each forecast period.")

    if kind == "correlation":
        return ("Map the primary correlation drivers and incorporate them into planning assumptions "
                "so the linkage is explicitly managed, not ignored.")

    if kind == "seasonality":
        return ("Apply seasonal adjustment to all trend monitoring and calibrate resource allocation "
                "to the confirmed demand cycle — not raw period-over-period figures.")

    pct_abs = abs(magnitude_pct or 0)
    pct_str = _pct(magnitude_pct)

    if polarity == "positive":
        if pct_abs >= 15:
            if archetype_id == "growth_story":
                return (f"Commission capacity planning and headcount alignment to sustain {metric}'s "
                        f"{pct_str} momentum. Identify the top 3 segments driving this growth "
                        "and double down on the winning conditions.")
            return (f"Prioritize capacity planning and resource allocation "
                    f"to sustain this {pct_str} growth rate into the next period. "
                    "Identify the top-performing segments and double down on what is working.")
        if pct_abs >= 5:
            return (f"Identify the highest-contributing segments driving {metric} "
                    f"and reinforce the conditions enabling this performance.")
        return (f"Maintain current trajectory for {metric} and use this stability window "
                f"to invest in future growth levers.")

    # negative — time-bound, named deliverables, action verbs
    if pct_abs >= 15:
        return (f"Initiate a root-cause analysis for {metric} immediately: "
                f"segment the {pct_str} decline by channel and geography, identify the top 3 recovery levers, "
                f"and present a 90-day turnaround plan at the next leadership review.")
    if pct_abs >= 5:
        return (f"Develop a targeted recovery plan for {metric} within the next planning cycle: "
                f"root-cause the top-impact segments and set measurable milestones "
                "before the next leadership review.")
    return (f"Monitor {metric} closely over the next two periods and investigate early-stage drivers "
            f"before the trend becomes structurally entrenched.")


# ── Value formatting for recommendations ─────────────────────────────────────

def _format_value(v: float, metric: str) -> str:
    """Format a raw value with currency or count heuristics."""
    if v is None:
        return "the lower bound"
    m_lower = metric.lower()
    is_currency = any(k in m_lower for k in ("revenue", "sales", "profit", "margin", "price", "cost", "income"))
    if is_currency:
        if abs(v) >= 1_000_000:
            return f"${v/1_000_000:.1f}M"
        if abs(v) >= 1_000:
            return f"${v/1_000:.0f}K"
        return f"${v:.0f}"
    if abs(v) >= 1_000_000:
        return f"{v/1_000_000:.1f}M"
    if abs(v) >= 1_000:
        return f"{v/1_000:.0f}K"
    return f"{v:.0f}"
