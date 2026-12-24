"""
Phase 66B Ruleset 1 (Metric Range Validation) + Ruleset 6 (Domain Constraints).

The "configurable constraint file" the mission brief asks for already exists: every knowledge
pack's ``kpis.json`` authors ``expected_range``/``impossible_values`` per KPI (Phase 65B's
``BusinessKPIContext``) — 12 of the 18 authored packs have it on 100% of their KPIs (confirmed by
direct inspection: crm, hpcl_asset_mgmt, hpcl_aviation, hpcl_esg_hse, hpcl_finance,
hpcl_procurement, hpcl_supply_chain, hr, logistics, manufacturing, marketing, saas). This module
READS that authored field rather than inventing a parallel constraint format. The 6 packs without
it (hpcl_lpg, hpcl_pipeline, hpcl_refinery, hpcl_retail, hpcl_terminal, retail — all early-authored,
pre-dating the ``expected_range`` convention) fall back to a conservative, generic "smell test"
(see ``_FALLBACK_PERCENT_ABS_MAX``) rather than a fabricated per-KPI bound — see
``DOMAIN_CONSTRAINTS.md`` for the full accounting.
"""

from __future__ import annotations

import re

from .models import (
    RULE_DOMAIN_CONSTRAINT,
    RULE_METRIC_RANGE,
    SEVERITY_HIGH,
    SEVERITY_MEDIUM,
    PlausibilityIssue,
)

# Fallback-only smell test: no authored range exists AND no pack resolved at all. A legitimate
# percent-format business metric (growth, margin, utilization) can exceed 100 or go negative, so
# this deliberately does NOT assume 0..100 — it only rejects values no real percent metric could
# plausibly reach, catching exactly the mission's own headline examples (Retention=8869%,
# Attrition=1154%) without false-positiving on e.g. Capex Utilization=150% or Revenue Growth=-40%.
_FALLBACK_PERCENT_ABS_MAX = 1000.0


def _clean(s) -> str:
    return str(s or "").strip()


def _parse_bound(token: str) -> float | None:
    token = token.strip().lstrip("+")
    if token in ("", "-", "inf", "infinity", "-inf"):
        return None
    try:
        return float(token)
    except ValueError:
        return None


def parse_expected_range(expected_range: str) -> tuple[float | None, float | None] | None:
    """Parse an authored ``expected_range`` string into ``(lo, hi)``. Returns ``None`` for
    ``"any"``/empty/unrecognized text — never fabricates a bound from unparseable authoring."""
    s = _clean(expected_range).lower()
    if not s or s == "any":
        return None
    if ".." in s:
        lo_s, hi_s = (p.strip() for p in s.split("..", 1))
        return (_parse_bound(lo_s), _parse_bound(hi_s))
    m = re.match(r"^>=\s*(-?\d+(?:\.\d+)?)$", s)
    if m:
        return (float(m.group(1)), None)
    m = re.match(r"^<=\s*(-?\d+(?:\.\d+)?)$", s)
    if m:
        return (None, float(m.group(1)))
    m = re.match(r"^>\s*(-?\d+(?:\.\d+)?)$", s)
    if m:
        return (float(m.group(1)), None)
    m = re.match(r"^<\s*(-?\d+(?:\.\d+)?)$", s)
    if m:
        return (None, float(m.group(1)))
    return None


def _concept_aliases(kpi, adapter) -> tuple[str, ...]:
    """v1.1 — the authored alias list for ``kpi``'s linked ontology concept (e.g. "sales" for the
    ``revenue`` concept), or ``()`` when the concept can't be loaded. Non-fatal: the column-level
    resolver (``enterprise_knowledge.index``) already matches against aliases when mapping a raw
    column to a concept, but ``find_authored_kpi``'s own lookup previously only checked the KPI's
    literal ``name``/``concept_id`` — so an authored alias like "Sales" for the "revenue" concept
    never matched a headline literally named "Sales", even though the SAME alias resolves the
    underlying column correctly one layer down. This closes that gap."""
    domain_fn = getattr(adapter, "business_domain", None)
    domain = domain_fn() if callable(domain_fn) else None
    pack_key = domain.to_dict().get("lineage", {}).get("knowledgePack", "") if domain is not None else ""
    if "/" not in pack_key or not kpi.concept_id:
        return ()
    org, bu = pack_key.split("/", 1)
    try:
        from enterprise_knowledge import get_store
        pack = get_store().get(org, bu)
        concept = pack.concepts.get(kpi.concept_id) if pack else None
    except Exception:
        return ()
    return tuple(concept.aliases) if concept else ()


def find_authored_kpi(metric: str, adapter):
    """Three-pass lookup: exact KPI name, then normalised concept_id, then — v1.1 — the linked
    concept's own authored aliases (closing the resolution gap ``_concept_aliases`` documents).
    The first two passes mirror ``narrative_enrichment.enrich._primary`` — duplicated here (a few
    lines) rather than imported, since that function is private to ``narrative_enrichment`` and
    returns an enrichment-specific tuple; this module only needs the KPI record. Public (used by
    ``qa_engine.checks.check_domain_constraints`` too)."""
    if adapter is None or not getattr(adapter, "is_available", False):
        return None
    m = _clean(metric).lower()
    if not m:
        return None
    m_norm = m.replace("_", " ")
    for k in adapter.resolved_kpis():
        if _clean(k.name).lower() == m:
            return k
    for k in adapter.resolved_kpis():
        if k.concept_id and _clean(k.concept_id).lower().replace("_", " ") == m_norm:
            return k
    for k in adapter.resolved_kpis():
        if m_norm in (_clean(a).lower().replace("_", " ") for a in _concept_aliases(k, adapter)):
            return k
    return None


def resolve_range(metric: str, value_format: str, adapter) -> tuple[float | None, float | None] | None:
    """The bound for ``metric``: authored ``expected_range`` first (Ruleset 6 — reads the pack's
    own constraint file), a conservative fallback second (Ruleset 1's smell test for percent-format
    values when no pack authors a bound), ``None`` (no check) otherwise."""
    kpi = find_authored_kpi(metric, adapter)
    if kpi is not None and getattr(kpi, "expected_range", ""):
        parsed = parse_expected_range(kpi.expected_range)
        if parsed is not None:
            return parsed
    if value_format == "percent":
        return (-_FALLBACK_PERCENT_ABS_MAX, _FALLBACK_PERCENT_ABS_MAX)
    return None


def check_metric_ranges(bundle, adapter) -> list[PlausibilityIssue]:
    """Ruleset 1 + 6: every figure with a resolvable range must fall inside it. An authored
    ``expected_range`` violation is HIGH severity (a pack explicitly said this is impossible); the
    generic fallback smell-test violation is MEDIUM (a wider, less precise net)."""
    issues: list[PlausibilityIssue] = []
    figures = getattr(bundle, "figures", None)
    registry = getattr(figures, "figures", None) if figures is not None else None
    if not registry:
        return issues
    for metric, fig in registry.items():
        value = getattr(fig, "value", None)
        if value is None:
            continue
        fmt = getattr(fig, "value_format", "number")
        kpi = find_authored_kpi(metric, adapter)
        authored = bool(kpi is not None and getattr(kpi, "expected_range", ""))
        bound = resolve_range(metric, fmt, adapter)
        if bound is None:
            continue
        lo, hi = bound
        if (lo is not None and value < lo) or (hi is not None and value > hi):
            rule = RULE_DOMAIN_CONSTRAINT if authored else RULE_METRIC_RANGE
            severity = SEVERITY_HIGH if authored else SEVERITY_MEDIUM
            bound_desc = f"[{lo if lo is not None else '-inf'} .. {hi if hi is not None else '+inf'}]"
            source = f"authored range for {kpi.name!r}" if authored else "fallback smell-test range"
            issues.append(PlausibilityIssue(
                rule=rule, severity=severity, subject=metric,
                message=(f"{metric} = {value:g} falls outside its plausible range {bound_desc} "
                         f"({source})."),
                action_taken="value suppressed for display",
            ))
    return issues


def sanitize_invalid_figures(bundle, issues: list[PlausibilityIssue]) -> int:
    """Ruleset 1's "do not display" behaviour: for every metric-range issue, null out the
    figure's ``value`` (an already-Optional field every consumer must already guard on) and stamp
    ``invalid_reason`` (new, additive, ``None`` by default — no existing consumer reads or breaks
    on it). Returns the number of figures sanitized."""
    figures = getattr(bundle, "figures", None)
    registry = getattr(figures, "figures", None) if figures is not None else None
    if not registry:
        return 0
    flagged = {i.subject for i in issues if i.rule in (RULE_METRIC_RANGE, RULE_DOMAIN_CONSTRAINT)}
    n = 0
    for metric in flagged:
        fig = registry.get(metric)
        if fig is None:
            continue
        try:
            fig.value = None
            fig.invalid_reason = "Unavailable due to invalid metric computation."
            n += 1
        except Exception:
            continue
    return n
