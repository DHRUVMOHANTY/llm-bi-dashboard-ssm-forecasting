"""
Phase 32 S4 — Risk Escalation Engine.

Generates COMPOUND risks when multiple individual risk signals combine into a
strategically significant threat that is greater than the sum of its parts.

The core insight: a deceleration risk alone is concerning. A dependency risk alone
is concerning. But when the metric that the business depends on is ALSO decelerating,
the combined risk — "we rely on a weakening engine" — deserves a category above either
individual signal.

Escalation rules (deterministic, no fabrication):

  Rule 1 — "Weakening Engine"
    IF dependency exists for a metric
    AND (forecast is negative OR deceleration risk exists for the same metric)
    THEN escalate: "Business relies on a weakening growth engine"

  Rule 2 — "Concentrated Fragility"
    IF concentration risk exists for a metric
    AND forecast risk exists for the same metric
    THEN escalate: "Growth outlook concentrated in a single factor with uncertain continuation"

  Rule 3 — "Margin Squeeze" (cross-metric)
    IF cross-metric dependency exists (monetization/margin_sacrifice kind)
    AND the dependency metric (Revenue) is growing while the dependent metric (Margin) is declining
    THEN escalate: "Top-line growth is masking margin deterioration"

If no compound signal exists: return []. Never fabricate.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .dependency_detector import Dependency


@dataclass
class CompoundRisk:
    """
    A compound risk synthesised from multiple individual evidence signals.

    These rank higher than individual risks because they represent structural fragility,
    not isolated observations.
    """
    title: str
    thesis: str              # the one sentence a board member should remember
    components: list[str]    # risk types combined (e.g. ["dependency", "deceleration"])
    dependency_driver: str | None   # the dependency at the centre
    severity: float          # 0–1 (elevated above component maximums)
    confidence: float        # 0–1 (min of component confidences — conservative)
    metric: str
    evidence: list[str] = field(default_factory=list)

    @property
    def score(self) -> float:
        return round(self.severity * self.confidence, 4)

    @property
    def type(self) -> str:
        return "compound"

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "type": "compound",
            "thesis": self.thesis,
            "components": self.components,
            "dependencyDriver": self.dependency_driver,
            "severity": round(self.severity, 3),
            "severity_label": _severity_label(self.severity),
            "confidence": round(self.confidence, 3),
            "score": self.score,
            "metric": self.metric,
            "evidence": self.evidence,
            "impact": self.thesis,   # alias for memo_prose compatibility
        }


# ── Escalation engine ─────────────────────────────────────────────────────────────

def escalate_risks(bundle, dependencies: list[Dependency]) -> list[CompoundRisk]:
    """
    Generate compound risks by combining existing bundle risks with extracted dependencies.

    Parameters
    ----------
    bundle       : AnalyticsBundle (or namespace with .risks and .forecasts)
    dependencies : already-extracted Dependency objects

    Returns list of CompoundRisk sorted by score descending. May be empty if no compound
    signal is detectable — that is the correct, honest result.
    """
    risks = list(getattr(bundle, "risks", None) or [])
    forecasts = dict(getattr(bundle, "forecasts", None) or {})
    compound: list[CompoundRisk] = []
    seen: set[tuple[str, str]] = set()  # (metric, rule) dedup

    # ── Rule 1 — Weakening Engine ──────────────────────────────────────────────────
    for dep in dependencies:
        if dep.kind in ("volume", "rate", "dimension"):
            metric = dep.metric
            if (metric, "weakening_engine") in seen:
                continue

            # Check if there's a deceleration or negative-forecast risk for this metric
            decel_risk = _find_risk(risks, metric, "deceleration")
            forecast_risk = _find_risk(risks, metric, "forecast")
            neg_forecast = _negative_forecast(metric, forecasts)

            if decel_risk or forecast_risk or neg_forecast:
                dep_sev = max(0.5, dep.strength)
                risk_sev = _risk_severity(decel_risk or forecast_risk)
                severity = min(1.0, max(dep_sev, risk_sev) + 0.10)  # escalated above components
                confidence = min(
                    dep.strength,
                    _risk_confidence(decel_risk or forecast_risk) or 0.7
                )
                driver = dep.driver
                forecast_clause = ""
                if neg_forecast is not None:
                    forecast_clause = (f" The {metric} forecast projects further deterioration "
                                       f"of approximately {abs(neg_forecast):.0f}%.")
                thesis = (f"The business relies heavily on {driver} to drive {metric}, "
                          f"but that driver is now weakening.{forecast_clause}")
                compound.append(CompoundRisk(
                    title=f"Weakening Engine: {metric} depends on a deteriorating driver",
                    thesis=thesis,
                    components=[_risk_type(decel_risk or forecast_risk), "dependency"],
                    dependency_driver=driver,
                    severity=severity,
                    confidence=confidence,
                    metric=metric,
                    evidence=dep.evidence + [_risk_impact(decel_risk or forecast_risk)],
                ))
                seen.add((metric, "weakening_engine"))

    # ── Rule 2 — Concentrated Fragility ──────────────────────────────────────────────
    for risk in risks:
        if _g(risk, "type") != "concentration":
            continue
        metric = _g(risk, "metric") or "Performance"
        if (metric, "concentrated_fragility") in seen:
            continue

        fore_risk = _find_risk(risks, metric, "forecast")
        neg_forecast = _negative_forecast(metric, forecasts)

        if fore_risk or neg_forecast:
            conc_dep = next((d for d in dependencies
                             if d.metric == metric and d.kind == "dimension"), None)
            driver_ref = _g(risk, "driver_ref") or (conc_dep.driver if conc_dep else "a single factor")
            conc_sev = _risk_severity(risk)
            fore_sev = _risk_severity(fore_risk) if fore_risk else 0.5
            severity = min(1.0, max(conc_sev, fore_sev) + 0.12)
            confidence = min(_risk_confidence(risk), _risk_confidence(fore_risk) or 0.7)
            thesis = (f"Growth in {metric} is concentrated in {driver_ref}, and the forward "
                      f"outlook for that driver is uncertain. A slowdown in {driver_ref} has no "
                      f"compensating buffer in the current portfolio.")
            compound.append(CompoundRisk(
                title=f"Concentrated Fragility: {metric} growth depends on one factor with an uncertain outlook",
                thesis=thesis,
                components=["concentration", _risk_type(fore_risk) or "forecast"],
                dependency_driver=driver_ref,
                severity=severity,
                confidence=confidence,
                metric=metric,
                evidence=[_risk_impact(risk), _risk_impact(fore_risk)],
            ))
            seen.add((metric, "concentrated_fragility"))

    # ── Rule 3 — Margin Squeeze (cross-metric) ────────────────────────────────────────
    cross_deps = [d for d in dependencies if d.kind == "cross_metric"]
    for dep in cross_deps:
        if (dep.metric, "margin_squeeze") in seen:
            continue
        # We need a negative signal on the dependent metric (Margin/Profit)
        dep_neg_forecast = _negative_forecast(dep.driver, forecasts)
        primary_pos = _positive_signal_metric(dep.metric, bundle)
        if primary_pos and dep_neg_forecast is not None:
            severity = min(1.0, dep.strength + 0.10)
            confidence = dep.strength * 0.85
            thesis = (f"Top-line {dep.metric} growth is masking deterioration in {dep.driver}. "
                      f"The business may be growing revenue at the cost of profitability — "
                      f"a pattern that compounds if the volume driver normalises.")
            compound.append(CompoundRisk(
                title=f"Margin Squeeze: {dep.metric} growth concealing {dep.driver} deterioration",
                thesis=thesis,
                components=["cross_metric", "forecast"],
                dependency_driver=dep.driver,
                severity=severity,
                confidence=confidence,
                metric=dep.metric,
                evidence=dep.evidence,
            ))
            seen.add((dep.metric, "margin_squeeze"))

    compound.sort(key=lambda c: -c.score)
    return compound


# ── Helpers ────────────────────────────────────────────────────────────────────────

def _find_risk(risks, metric: str, risk_type: str):
    for r in risks:
        if _g(r, "type") == risk_type and (_g(r, "metric") == metric or metric is None):
            return r
    return None


def _negative_forecast(metric: str, forecasts: dict) -> float | None:
    fr = forecasts.get(metric)
    if fr is None:
        return None
    growth = getattr(fr, "projected_growth_pct", None)
    if growth is None:
        return None
    return growth if growth < 0 else None


def _positive_signal_metric(metric: str, bundle) -> bool:
    """Return True if there's a positive figure delta for the metric."""
    figures = getattr(bundle, "figures", None)
    if figures is None:
        return False
    fig = (figures.get(metric) if isinstance(figures, dict)
           else getattr(figures, "figures", {}).get(metric))
    if fig is None:
        return False
    delta = getattr(fig, "delta_pct", None)
    return delta is not None and delta > 0


def _risk_severity(risk) -> float:
    if risk is None:
        return 0.0
    sev = _g(risk, "severity")
    if isinstance(sev, str):
        return {"high": 0.75, "moderate": 0.5, "low": 0.25, "critical": 0.95}.get(sev, 0.5)
    return float(sev or 0.5)


def _risk_confidence(risk) -> float | None:
    if risk is None:
        return None
    return float(_g(risk, "confidence") or 0.6)


def _risk_impact(risk) -> str:
    if risk is None:
        return ""
    return str(_g(risk, "impact") or "")


def _risk_type(risk) -> str:
    if risk is None:
        return "unknown"
    return str(_g(risk, "type") or "unknown")


def _severity_label(s: float) -> str:
    if s >= 0.7:
        return "high"
    if s >= 0.4:
        return "moderate"
    return "low"


def _g(obj, attr):
    if isinstance(obj, dict):
        return obj.get(attr)
    return getattr(obj, attr, None)
