"""
Phase 31 S3 — Opportunity Intelligence.

Evidence-backed growth opportunities synthesised from what the bundle ALREADY found: the
forecast-aware recommendations (growth/opportunity types), the drivers (an under-exploited
secondary contributor), and the relationships. No generic advice ("expand internationally") can
appear — every opportunity is tied to an observed signal, so it is inherently grounded.
"""
from __future__ import annotations

from .models import Opportunity


def build_opportunities(bundle, relationships=None, *, max_opps: int = 4) -> list[Opportunity]:
    recs = list(getattr(bundle, "recommendations_v2", None) or [])
    drivers = list(getattr(bundle, "drivers", None) or [])
    risks = list(getattr(bundle, "risks", None) or [])

    out: list[Opportunity] = []
    seen: set[str] = set()

    # 1) Growth / opportunity recommendations are opportunities by construction (evidence-backed).
    for r in recs:
        if getattr(r, "type", "") not in ("growth", "opportunity"):
            continue
        title = getattr(r, "title", "") or getattr(r, "action", "")
        if not title or title in seen:
            continue
        seen.add(title)
        out.append(Opportunity(
            title=title,
            rationale=getattr(r, "rationale", ""),
            expected_impact=getattr(r, "expected_impact", ""),
            confidence=float(getattr(r, "confidence", 0.6) or 0.6),
            evidence=list(getattr(r, "supporting_forecasts", []) or [])
                     + list(getattr(r, "supporting_drivers", []) or []),
        ))

    # 2) Under-exploited secondary driver alongside a concentration risk → diversification upside.
    conc = next((r for r in risks if getattr(r, "type", "") in ("concentration", "forecast")), None)
    exclude = getattr(conc, "driver_ref", None) if conc is not None else None
    secondary = _secondary_growth_driver(drivers, exclude_value=exclude)
    if conc is not None and secondary is not None:
        val = getattr(secondary, "dimension_value", None)
        metric = getattr(secondary, "metric", "the business")
        if val and val not in seen:
            seen.add(val)
            out.append(Opportunity(
                title=f"Scale {val} to diversify {metric} growth",
                rationale=(f"{val} is already contributing to {metric} growth while the headline "
                           f"remains concentrated in a single segment — a faster-growing, "
                           f"under-leveraged source of expansion."),
                expected_impact=(f"Reduces concentration risk while adding a second growth engine "
                                 f"for {metric}."),
                confidence=round(min(0.85, float(getattr(secondary, "confidence", 0.6) or 0.6)), 3),
                evidence=[getattr(secondary, "explanation", ""), getattr(conc, "title", "")],
            ))

    return out[:max_opps]


def _secondary_growth_driver(drivers, exclude_value=None):
    """A non-dominant positive growth contributor (10–50% of the change) that is NOT the already-
    concentrated value — i.e. the under-exploited engine worth scaling."""
    positives = sorted(
        (d for d in drivers if getattr(d, "direction", "") == "positive"
         and getattr(d, "driver_type", "") == "growth"
         and getattr(d, "dimension_value", None) != exclude_value),
        key=lambda d: -abs(getattr(d, "contribution_pct", 0) or 0))
    for d in positives:
        pct = abs(getattr(d, "contribution_pct", 0) or 0)
        if 10.0 <= pct <= 50.0:
            return d
    return None
