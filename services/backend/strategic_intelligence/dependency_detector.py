"""
Phase 32 S2 — Dependency Detection Engine.

Detects explicit "X depends on Y" patterns from existing evidence in the bundle.
This is the most strategically important signal: a business that depends on a single
driver is fragile even when performance looks healthy.

Sources:
  1. risk_engine 'dependency' type — volume or rate PVM dependency
  2. risk_engine 'concentration' type — dimension-value dependency
  3. insight_graph relationship observations — cross-metric dependency
     (monetization, aov_decline, margin_sacrifice patterns)

Output: Dependency objects that feed compound risk detection and strategic scoring.
Never fabricates — only extracts from existing evidence.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Dependency:
    """
    A detected 'metric depends on driver' relationship.

    strength:  0–1 (how much of the metric's change is attributable to this driver)
    kind:      volume | rate | dimension | cross_metric
    evidence:  the concrete facts supporting this dependency (for auditability)
    """
    metric: str
    driver: str                  # what the metric depends on
    strength: float              # 0–1
    evidence: list[str] = field(default_factory=list)
    kind: str = "dimension"      # volume | rate | dimension | cross_metric

    def to_dict(self) -> dict:
        return {
            "metric": self.metric,
            "driver": self.driver,
            "strength": round(self.strength, 3),
            "evidence": self.evidence,
            "kind": self.kind,
        }


# ── Extraction logic ───────────────────────────────────────────────────────────────

def extract_dependencies(bundle, relationships=None) -> list[Dependency]:
    """
    Extract all detectable dependencies from the bundle + insight graph relationships.

    Parameters
    ----------
    bundle       : AnalyticsBundle (or any namespace with .risks and .drivers)
    relationships: list[RelationshipObservation] — from the insight graph (optional)

    Returns sorted list (strongest dependency first).
    """
    deps: list[Dependency] = []
    seen: set[tuple[str, str]] = set()   # (metric, driver) dedup key

    def _add(dep: Dependency) -> None:
        key = (dep.metric, dep.driver)
        if key not in seen:
            seen.add(key)
            deps.append(dep)

    # ── Source 1: PVM dependency risks (volume or rate drives ≥75% of change) ──────
    for risk in _iter(bundle, "risks"):
        if _g(risk, "type") == "dependency":
            metric = _g(risk, "metric") or "Performance"
            driver_ref = _g(risk, "driver_ref") or "a single operational factor"
            impact = _g(risk, "impact") or ""
            title = _g(risk, "title") or ""
            score = float(_g(risk, "score") or _g(risk, "severity") or 0.6)
            # Determine volume vs rate from the title/driver_ref text
            kind = "volume"
            if isinstance(driver_ref, str) and "rate" in driver_ref.lower():
                kind = "rate"
            elif isinstance(title, str) and "rate" in title.lower():
                kind = "rate"
            evidence = [e for e in [impact, title] if e]
            _add(Dependency(metric=metric, driver=driver_ref, strength=min(1.0, score * 1.2),
                            evidence=evidence, kind=kind))

    # ── Source 2: Concentration risks (single dimension-value drives ≥60% of change) ─
    for risk in _iter(bundle, "risks"):
        if _g(risk, "type") == "concentration":
            metric = _g(risk, "metric") or "Performance"
            driver_ref = _g(risk, "driver_ref") or "a dominant segment"
            impact = _g(risk, "impact") or ""
            score = float(_g(risk, "score") or _g(risk, "severity") or 0.5)
            _add(Dependency(metric=metric, driver=driver_ref, strength=min(1.0, score * 1.1),
                            evidence=[impact] if impact else [], kind="dimension"))

    # ── Source 3: Concentration drivers (driver_type='concentration') ────────────────
    for driver in _iter(bundle, "drivers"):
        if _g(driver, "driver_type") == "concentration":
            metric = _g(driver, "metric") or "Performance"
            dim_val = _g(driver, "dimension_value") or "a dominant segment"
            pct = float(_g(driver, "contribution_pct") or 60.0)
            expl = _g(driver, "explanation") or ""
            _add(Dependency(metric=metric, driver=dim_val, strength=min(1.0, pct / 100.0),
                            evidence=[expl] if expl else [], kind="dimension"))

    # ── Source 4: Cross-metric dependencies from relationship observations ────────────
    for rel in (relationships or []):
        kind_str = getattr(rel, "kind", "") or ""
        obs = getattr(rel, "observation", "") or ""
        impl = getattr(rel, "implication", "") or ""
        conf = float(getattr(rel, "confidence", 0.5))
        metrics = list(getattr(rel, "metrics", []) or [])

        if kind_str in ("monetization",) and len(metrics) >= 2:
            # Revenue depends on Customer Count (or similar)
            _add(Dependency(metric=metrics[0], driver=metrics[1], strength=conf,
                            evidence=[obs, impl] if obs else [impl],
                            kind="cross_metric"))

        elif kind_str in ("margin_sacrifice",) and len(metrics) >= 2:
            # Profit margin depends on Revenue mix / Volume decision
            _add(Dependency(metric=metrics[0], driver=metrics[1], strength=conf,
                            evidence=[obs, impl] if obs else [impl],
                            kind="cross_metric"))

        elif kind_str in ("aov_decline",) and len(metrics) >= 2:
            _add(Dependency(metric=metrics[0], driver=metrics[1], strength=conf,
                            evidence=[obs] if obs else [],
                            kind="cross_metric"))

    # Sort strongest dependency first; break ties by kind (cross_metric = most strategic)
    kind_priority = {"cross_metric": 0, "dimension": 1, "volume": 2, "rate": 3}
    deps.sort(key=lambda d: (-d.strength, kind_priority.get(d.kind, 9)))
    return deps


# ── Helpers ────────────────────────────────────────────────────────────────────────

def _iter(bundle, attr):
    return list(getattr(bundle, attr, None) or [])


def _g(obj, attr):
    if isinstance(obj, dict):
        return obj.get(attr)
    return getattr(obj, attr, None)
