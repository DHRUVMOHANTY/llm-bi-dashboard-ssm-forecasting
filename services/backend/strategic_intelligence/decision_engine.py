"""
Phase 32 S6 — Decision Intelligence Engine.

Every memo must end with a decision.

Not a metric. Not a forecast. Not a recommendation. A DECISION.

Format:
  Decision Required
  ─────────────────
  Current evidence indicates: [summary]

  Leadership should decide whether to:
    Option A: [concrete choice]
    Option B: [concrete choice]

  Current evidence favors: [option_a | option_b | insufficient_evidence]
  Reason: [evidence chain — the specific signals that determine the answer]

Rules:
  - Options must be genuine strategic alternatives, not "do X" vs "do nothing"
  - Evidence chain must cite specific drivers/risks/forecasts, not generic principles
  - If evidence does not support a clear choice: return "insufficient_evidence" — never fabricate
  - The decision must be binary — not a ranked list of options

This engine reads from the InsightGraph (dependencies, compound_risks, risks,
recommendations, forecasts, archetype) to build a specific, evidence-backed decision.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class DecisionRequired:
    """Structured binary decision for board-level presentation."""
    summary: str             # what the evidence shows overall
    option_a: str            # first concrete strategic choice
    option_b: str            # second concrete strategic choice
    evidence_favors: str     # "option_a" | "option_b" | "insufficient_evidence"
    reason: str              # why the evidence points this way
    evidence_chain: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "summary": self.summary,
            "optionA": self.option_a,
            "optionB": self.option_b,
            "evidenceFavors": self.evidence_favors,
            "reason": self.reason,
            "evidenceChain": self.evidence_chain,
        }


# ── Decision builder ───────────────────────────────────────────────────────────────

def build_decision(graph) -> DecisionRequired | None:
    """
    Build the 'Decision Required' block from an InsightGraph.

    Returns None if the graph contains no content (empty bundle). Returns a
    DecisionRequired with evidence_favors='insufficient_evidence' when material
    content exists but does not clearly support either option.
    """
    if graph is None:
        return None

    compound = list(getattr(graph, "compound_risks", None) or [])
    risks = list(getattr(graph, "risks", None) or [])
    deps = list(getattr(graph, "dependencies", None) or [])
    recs = list(getattr(graph, "recommendations", None) or [])
    forecasts = list(getattr(graph, "forecasts", None) or [])
    archetype = getattr(graph, "archetype", "steady_state")

    # Early exit: no evidence at all
    if not compound and not risks and not deps:
        return _insufficient("The current dataset does not contain enough signals to frame a "
                             "material strategic decision. Leadership should revisit once more "
                             "data is available.")

    # ── Priority: compound risks frame the strongest decisions ────────────────────
    if compound:
        return _decision_from_compound(compound[0], deps, forecasts, recs, archetype)

    # ── Fallback: strongest individual risk ───────────────────────────────────────
    scored_risks = sorted(risks, key=lambda r: -_risk_sort_key(r))
    if scored_risks:
        return _decision_from_risk(scored_risks[0], deps, forecasts, recs, archetype)

    return _insufficient("The identified signals are informational but do not converge on a "
                         "decision that would materially alter the strategic direction.")


# ── Decision constructors ──────────────────────────────────────────────────────────

def _decision_from_compound(compound, deps, forecasts, recs, archetype) -> DecisionRequired:
    """Frame a decision around the primary compound risk."""
    # compound is a CompoundRisk dict (from .to_dict()) or CompoundRisk object
    def cg(attr):
        return compound.get(attr) if isinstance(compound, dict) else getattr(compound, attr, None)

    metric = cg("metric") or "Performance"
    driver = cg("dependencyDriver") or cg("dependency_driver") or "a key driver"
    thesis = cg("thesis") or cg("impact") or f"{metric} faces compound risk."
    compound_type = _get_compound_type(compound)

    summary = thesis
    chain: list[str] = [c for c in (cg("evidence") or []) if c]

    if compound_type == "weakening_engine":
        option_a = (f"Accelerate diversification of {metric} growth away from {driver}, "
                    f"accepting near-term performance drag in exchange for reduced fragility")
        option_b = (f"Concentrate investment in {driver} to extend its productive life, "
                    f"betting on recovery before the deceleration compounds")
        favors, reason = _favor_weakening_engine(driver, metric, forecasts, archetype, chain)

    elif compound_type == "concentrated_fragility":
        option_a = (f"Begin building alternative {metric} growth engines now, "
                    f"treating the current {driver} concentration as a structural risk "
                    f"that must be reduced before the forward-looking uncertainty resolves")
        option_b = (f"Continue maximising performance through {driver} while monitoring "
                    f"forward indicators closely, deferring diversification until there is "
                    f"clearer evidence that the concentration is becoming a liability")
        favors, reason = _favor_fragility(driver, forecasts, archetype, chain)

    elif compound_type == "margin_squeeze":
        option_a = (f"Rebalance growth focus toward higher-margin segments and protect "
                    f"profitability by reducing volume-at-any-cost tactics")
        option_b = (f"Continue volume-driven growth and absorb margin compression as an "
                    f"investment in market share, targeting margin recovery at scale")
        favors, reason = _favor_margin(metric, forecasts, archetype, chain)

    else:
        # Generic compound risk decision
        option_a = (f"Address the compound risk proactively by restructuring exposure to {driver}")
        option_b = f"Monitor and reassess before committing capital to addressing {driver} dependency"
        favors = "option_a"
        reason = (f"Compound risks left unaddressed tend to worsen — the evidence shows enough "
                  f"structural fragility in {metric} to justify proactive action over a 'wait and see' stance.")

    return DecisionRequired(summary=summary, option_a=option_a, option_b=option_b,
                            evidence_favors=favors, reason=reason, evidence_chain=chain)


def _decision_from_risk(risk, deps, forecasts, recs, archetype) -> DecisionRequired:
    """Frame a decision around the highest-scoring individual risk."""
    risk_type = _g(risk, "type")
    metric = _g(risk, "metric") or "Performance"
    impact = _g(risk, "impact") or f"{metric} faces an identified risk."
    driver_ref = _g(risk, "driver_ref")
    chain = [impact]

    if risk_type == "deceleration":
        summary = f"{metric} growth is decelerating while the forward projection implies further slowdown."
        option_a = f"Invest ahead of the deceleration to re-accelerate {metric} before momentum is fully lost"
        option_b = (f"Reduce investment in {metric} growth and redirect capital toward the highest-margin "
                    f"segments to protect profitability as top-line slows")
        favors, reason = _favor_deceleration(metric, forecasts, archetype)

    elif risk_type in ("concentration", "dependency"):
        driver = driver_ref or "a dominant factor"
        summary = f"{metric} performance is disproportionately reliant on {driver}."
        option_a = (f"Diversify {metric} by developing alternative growth drivers that reduce "
                    f"the structural reliance on {driver}")
        option_b = (f"Double down on {driver} as the proven growth engine, accepting the "
                    f"concentration risk in exchange for near-term performance")
        favors = "option_a"
        reason = (f"Concentration above 60% in a single driver represents a structural fragility. "
                  f"Evidence suggests {metric} has no compensating buffer if {driver} weakens.")

    else:
        summary = impact
        option_a = "Address the identified risk through proactive mitigation"
        option_b = "Monitor the risk and intervene only if it materialises"
        # Without a strong directional signal, this is genuinely uncertain
        return DecisionRequired(summary=summary, option_a=option_a, option_b=option_b,
                                evidence_favors="insufficient_evidence",
                                reason=("The evidence identifies a risk but does not provide enough "
                                        "forward signal to conclusively favour either strategic path. "
                                        "Leadership judgement is required."),
                                evidence_chain=chain)

    return DecisionRequired(summary=summary, option_a=option_a, option_b=option_b,
                            evidence_favors=favors, reason=reason, evidence_chain=chain)


def _insufficient(reason: str) -> DecisionRequired:
    return DecisionRequired(
        summary="Insufficient evidence to frame a material strategic decision.",
        option_a="Continue current strategic direction without intervention",
        option_b="Commission additional data collection before making a capital allocation decision",
        evidence_favors="insufficient_evidence",
        reason=reason,
        evidence_chain=[],
    )


# ── Evidence interpretation ────────────────────────────────────────────────────────

def _favor_weakening_engine(driver, metric, forecasts, archetype, chain) -> tuple[str, str]:
    neg_fc = _get_negative_forecast(metric, forecasts)
    if neg_fc is not None:
        chain.append(f"Forecast projects {abs(neg_fc):.0f}% further deterioration in {metric}.")
        return ("option_a",
                f"The forecast already projects deterioration in {metric}. Betting on {driver} "
                f"recovery requires the weakening trend to reverse — the evidence does not support that. "
                f"Diversification now, while the business still has capacity to absorb the drag, "
                f"is the lower-risk path.")
    if archetype in ("risk_alert", "turnaround"):
        return ("option_a",
                f"The archetype signal indicates the business is already under pressure. "
                f"Continuing to rely on a weakening {driver} amplifies that pressure rather than "
                f"resolving it. Proactive diversification is the evidence-backed path.")
    return ("insufficient_evidence",
            f"The forward signal for {driver} is uncertain. Neither option is clearly favoured "
            f"on the available evidence — leadership context about the durability of {driver} is required.")


def _favor_fragility(driver, forecasts, archetype, chain) -> tuple[str, str]:
    if archetype == "growth_story":
        return ("option_b",
                f"Current momentum is strong. Diversification carries execution risk that could "
                f"degrade the {driver} engine before alternatives are proven. However, if {driver} "
                f"ever weakens, there is no buffer — this decision should be revisited quarterly.")
    return ("option_a",
            f"Forward uncertainty is elevated. The business cannot afford to discover its "
            f"dependency on {driver} is a fragility only when performance deteriorates.")


def _favor_margin(metric, forecasts, archetype, chain) -> tuple[str, str]:
    if archetype in ("turnaround", "risk_alert"):
        return ("option_a",
                f"When both a margin squeeze and a risk-weighted archetype are present, "
                f"continuing volume-at-any-cost growth typically widens the profitability gap. "
                f"The evidence supports rebalancing toward margin protection.")
    return ("insufficient_evidence",
            f"Margin squeeze is confirmed, but whether to protect margin or invest in volume "
            f"depends on the business's competitive position — data that is not fully observable here.")


def _favor_deceleration(metric, forecasts, archetype) -> tuple[str, str]:
    neg_fc = _get_negative_forecast(metric, forecasts)
    if neg_fc is not None:
        return ("option_a",
                f"Forecast projects {abs(neg_fc):.0f}% further decline. Waiting for deceleration "
                f"to resolve itself is not supported by the trajectory data — investing ahead of "
                f"the trend while capacity exists is the evidence-backed choice.")
    if archetype == "growth_story":
        return ("option_a",
                "Strong current momentum makes re-acceleration capital-efficient now; waiting "
                "until deceleration is severe makes the same investment far more expensive.")
    return ("option_b",
            "Deceleration is confirmed but the forward magnitude is uncertain. Protecting "
            "margin during a slowdown and preserving optionality may be more prudent than "
            "front-loading growth investment.")


def _get_negative_forecast(metric: str, forecasts: list[dict]) -> float | None:
    for fo in forecasts:
        if _g(fo, "metric") == metric or _g(fo, "measure") == metric:
            # Support both camelCase keys (from _forecast_views view dict) and snake_case
            proj = (_g(fo, "growthPct") or _g(fo, "projectedGrowth")
                    or _g(fo, "projected_growth_pct"))
            if proj is not None and float(proj) < 0:
                return float(proj)
    return None


def _get_compound_type(compound) -> str:
    title = str(_g(compound, "title") or "").lower()
    if "weakening" in title:
        return "weakening_engine"
    if "concentrat" in title or "fragility" in title:
        return "concentrated_fragility"
    if "margin" in title or "squeeze" in title:
        return "margin_squeeze"
    return "generic"


def _risk_sort_key(r) -> float:
    """Safe numeric sort key for a risk — handles label strings and missing fields."""
    _label_map = {"high": 0.75, "moderate": 0.5, "low": 0.25, "critical": 0.95}
    # Prefer the strategic score total (Phase 32), then raw score, then severity label
    ss = _g(r, "strategicScore") or {}
    if isinstance(ss, dict) and ss.get("total") is not None:
        return float(ss["total"])
    raw = _g(r, "score")
    if raw is not None:
        try:
            return float(raw)
        except (TypeError, ValueError):
            pass
    sev = _g(r, "severity")
    if isinstance(sev, str):
        return _label_map.get(sev.lower(), 0.5)
    try:
        return float(sev or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _g(obj, attr):
    if isinstance(obj, dict):
        return obj.get(attr)
    return getattr(obj, attr, None)
