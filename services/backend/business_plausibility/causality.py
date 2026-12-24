"""
v2.0 Task 3/4 — Business Causality Validation (Ruleset 8).

Audit finding (``BUSINESS_CAUSALITY_AUDIT.md``): every domain pack's ``narratives.json`` already
authors a ``kpi_dependency_graph`` — real, per-domain, business-valid causal relationships (e.g.
HR: ``"payroll_cost": ["headcount", "job_grade"]``, ``"employee_retention_rate":
["employee_engagement_score", "internal_mobility_rate", "employee_satisfaction"]``) — and a
repo-wide search confirmed ZERO runtime consumers of this key before this phase. This module
activates it as a live validity check, rather than inventing a new causal ontology or hardcoding
any specific metric pair.

This is additive (Ruleset 8), not a replacement for Ruleset 3's curated-keyword overreach check
(``semantics.py``) — the two catch different failure modes: Ruleset 3 catches a metric-to-
abstract-conclusion jump ("Payroll Cost rising" -> "Capability"); this catches a metric-to-METRIC
pairing named together in narrative text that the domain's own authoring does not relate (e.g.
"Customer Lifetime Value" and "Record Count" in the same sentence, with neither concept's
authored dependency-graph entry naming the other).

Honestly ``n/a`` (empty issue list, never a false pass OR a fabricated fail) whenever the domain
has no dependency graph authored, or fewer than two KPIs resolve to compare — absence of
authoring is never treated as a defect, matching this project's established QA convention.
"""
from __future__ import annotations

from .models import SEVERITY_MEDIUM, RULE_CAUSAL_VALIDITY, PlausibilityIssue
from .semantics import _sentences, collect_texts


def _dependency_graph(adapter) -> dict[str, list[str]]:
    """The resolved pack's authored ``kpi_dependency_graph``: concept_id -> [related concept_ids]."""
    domain_fn = getattr(adapter, "business_domain", None) if adapter is not None else None
    domain = domain_fn() if callable(domain_fn) else None
    if domain is None:
        return {}
    pack_key = domain.to_dict().get("lineage", {}).get("knowledgePack", "")
    if "/" not in pack_key:
        return {}
    org, bu = pack_key.split("/", 1)
    try:
        from enterprise_knowledge import get_store
        pack = get_store().get(org, bu)
    except Exception:
        return {}
    if pack is None:
        return {}
    graph = pack.narratives.get("kpi_dependency_graph") or {}
    return {str(k): [str(v) for v in vs] for k, vs in graph.items()}


def _related(a: str, b: str, graph: dict[str, list[str]]) -> bool:
    return b in graph.get(a, ()) or a in graph.get(b, ())


def _concept_names(adapter) -> dict[str, str]:
    """concept_id -> lowercased KPI display name, for every KPI this domain's adapter resolves —
    used to detect which two authored concepts (if any) a narrative sentence names together."""
    resolved = getattr(adapter, "resolved_kpis", None)
    kpis = resolved() if callable(resolved) else None
    out: dict[str, str] = {}
    for k in (kpis or []):
        cid = getattr(k, "concept_id", None)
        name = getattr(k, "name", None)
        if cid and name:
            out[cid] = name.lower()
    return out


def check_causal_validity(bundle, briefing, decision_pkg, adapter) -> list[PlausibilityIssue]:
    """Ruleset 8: a sentence naming two DIFFERENT authored KPIs together must be an authored,
    business-valid relationship — not an invented pairing. Only flags when at least one of the
    two concepts HAS a dependency-graph entry authored (positive evidence the pack curated its
    relationships) but neither entry names the other; never flags when neither concept has any
    graph coverage at all (absence of evidence, not evidence of absence)."""
    graph = _dependency_graph(adapter)
    if not graph:
        return []
    names = _concept_names(adapter)
    if len(names) < 2:
        return []
    issues: list[PlausibilityIssue] = []
    for subject, text in collect_texts(bundle, briefing, decision_pkg):
        for sentence in _sentences(text):
            s_low = sentence.lower()
            mentioned = [cid for cid, name in names.items() if name in s_low]
            if len(mentioned) < 2:
                continue
            for i, a in enumerate(mentioned):
                for b in mentioned[i + 1:]:
                    if a == b or _related(a, b, graph):
                        continue
                    if a not in graph and b not in graph:
                        continue   # no authored coverage for either — honest unknown, not a defect
                    issues.append(PlausibilityIssue(
                        rule=RULE_CAUSAL_VALIDITY, severity=SEVERITY_MEDIUM, subject=subject,
                        message=f"\"{sentence.strip()}.\" names {names[a]!r} and {names[b]!r} "
                                f"together, but the authored domain relationships do not list "
                                f"either as related to the other.",
                    ))
    return issues
