"""
Phase 69, Module 6 — Driver Attribution (Driver -> Mechanism -> Evidence -> Magnitude -> Confidence).

Wraps the SAME ``driver_engine.Driver`` objects the platform already computes (Phase 29B.1 —
contribution-to-change, never re-derived here) with a business ``mechanism`` clause: the target
metric's authored causal-graph PARENTS, together with each parent's own currently-observed move
(from ``bundle.findings``, same as every narrative surface). This is deliberately bounded to the
KPI level: the mission's own example ("Payroll growth is concentrated in IT — evidence: headcount
+12%, hiring +18%, overtime +6%") would require correlating a driver's DIMENSION SEGMENT (e.g. "IT")
against other KPIs' values within that same segment — the v2.0 audit found this architecturally
impossible today (``driver_engine``/``entity_intelligence`` are single-metric by design; see
``BUSINESS_CAUSALITY_AUDIT.md``). Rather than fabricate that segment-level join, this module gives
an honest, KPI-level mechanism grounded in authored relationships and observed parent movement —
real evidence, bounded scope, never invented correlation.
"""
from __future__ import annotations

from ._common import observed_move, pack_for, resolve_concept
from .models import CausalGraph, DriverExplanation


def _mechanism_and_evidence(metric: str, bundle, adapter,
                             graph: CausalGraph) -> tuple[str, tuple[str, ...]]:
    concept = resolve_concept(metric, adapter)
    pack = pack_for(adapter)
    if concept is None or pack is None:
        return "", ()
    parent_ids = graph.parents_of(concept.id)
    if not parent_ids:
        return "", ()
    parent_names, evidence = [], []
    for pid in parent_ids:
        parent = pack.concepts.get(pid)
        if parent is None:
            continue
        parent_names.append(parent.name)
        direction, mag = observed_move(parent.name, bundle, adapter)
        if direction == "flat":
            continue
        mag_str = f"{mag:+.0f}%" if mag is not None else direction
        evidence.append(f"{parent.name} {mag_str}")
    if not parent_names:
        return "", ()
    mechanism = (f"{concept.name} moves with {', '.join(parent_names)} — an authored business "
                 f"relationship, not a statistical coincidence.")
    return mechanism, tuple(evidence)


def explain_drivers(metric: str, bundle, adapter, graph: CausalGraph) -> list[DriverExplanation]:
    """Every existing ``Driver`` for ``metric``, enriched with a mechanism clause. Mechanism/evidence
    are "" / () — never guessed — when the metric has no authored causal-graph parents."""
    drivers = [d for d in (getattr(bundle, "drivers", None) or [])
               if getattr(d, "metric", None) == metric]
    if not drivers:
        return []
    mechanism, evidence = _mechanism_and_evidence(metric, bundle, adapter, graph)
    out = []
    for d in drivers:
        out.append(DriverExplanation(
            metric=metric, dimension_value=getattr(d, "dimension_value", None),
            direction=getattr(d, "direction", "neutral"),
            contribution_pct=getattr(d, "contribution_pct", None),
            mechanism=mechanism, evidence=evidence,
            confidence=getattr(d, "confidence", 0.5), explanation=getattr(d, "explanation", "")))
    return out
