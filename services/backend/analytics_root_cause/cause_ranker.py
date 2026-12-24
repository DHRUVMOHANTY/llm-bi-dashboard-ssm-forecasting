"""
Phase 71, Steps 4/5/6/11 — Failure Clustering, Module Impact, Rule Impact, Priority Matrix.

Pure aggregation over already-computed :class:`~.models.Attribution` objects — no new evaluation
logic. Every percentage/count here is a direct tally of Phase 70's own findings joined against
Phase 71's static attribution table.
"""
from __future__ import annotations

from collections import Counter, defaultdict

from .models import Attribution, ModuleImpact, RepairAction, RuleImpact


def cluster_failures(attributions: list[Attribution]) -> dict[str, Counter]:
    """Step 4 — per failure code, how many instances trace to each distinct rule (e.g. "23 wrong
    headlines" -> "15 caused by rule X, 5 by rule Y, ...")."""
    clusters: dict[str, Counter] = defaultdict(Counter)
    for a in attributions:
        clusters[a.code][a.rule] += 1
    return dict(clusters)


def module_impact(attributions: list[Attribution], total_dashboards: int) -> list[ModuleImpact]:
    """Step 5 — modules ranked by how many dashboards they caused a failure in."""
    by_module: dict[str, ModuleImpact] = {}
    for a in attributions:
        m = by_module.setdefault(a.module, ModuleImpact(module=a.module, failure_count=0))
        m.failure_count += 1
        m.dashboard_ids.add(a.dashboard_id)
        m.codes.add(a.code)
    ranked = sorted(by_module.values(), key=lambda m: -len(m.dashboard_ids))
    return ranked


def module_impact_pct(impacts: list[ModuleImpact], total_dashboards: int) -> list[tuple[ModuleImpact, float]]:
    if total_dashboards == 0:
        return [(m, 0.0) for m in impacts]
    return [(m, 100.0 * len(m.dashboard_ids) / total_dashboards) for m in impacts]


def rule_impact(attributions: list[Attribution]) -> list[RuleImpact]:
    """Step 6 — deterministic rules ranked by how many dashboards they caused a failure in."""
    by_rule: dict[tuple[str, str], RuleImpact] = {}
    for a in attributions:
        key = (a.rule, a.module)
        r = by_rule.setdefault(key, RuleImpact(rule=a.rule, module=a.module, failure_count=0))
        r.failure_count += 1
        r.dashboard_ids.add(a.dashboard_id)
    return sorted(by_rule.values(), key=lambda r: -len(r.dashboard_ids))


def priority_matrix(attributions: list[Attribution]) -> list[RepairAction]:
    """Step 11 — repairs ranked by how many DISTINCT dashboards they would fix if applied. This is
    the mission's own Step 12 point made concrete: rank by platform-wide impact, never by
    single-dashboard content."""
    by_repair: dict[str, RepairAction] = {}
    for a in attributions:
        r = by_repair.setdefault(a.repair, RepairAction(repair=a.repair, module=a.module))
        r.codes.add(a.code)
        r.dashboard_ids.add(a.dashboard_id)
    return sorted(by_repair.values(), key=lambda r: -len(r.dashboard_ids))
