"""
Phase 69 — shared, read-only lookups every EBRE module builds on.

Nothing here computes business meaning; it resolves a metric NAME to the SAME authored records
every other engine this session already reads (``executive_metric_intelligence``'s concept lookup,
``business_plausibility``'s KPI lookup, the pack's own ``kpi_dependency_graph``), and reads a
metric's observed direction off the SAME ``bundle.findings`` every narrative surface already
renders from. No new resolution algorithm, no new causal ontology — one shared join, reused by
every module in this package so EBRE never re-derives (or disagrees with) what the rest of the
platform already knows.
"""
from __future__ import annotations

from enterprise_knowledge.models import Concept, KnowledgePack


def pack_for(adapter) -> KnowledgePack | None:
    """The resolved domain's ``KnowledgePack`` (concepts + narratives.json), or ``None``."""
    if adapter is None:
        return None
    domain_fn = getattr(adapter, "business_domain", None)
    domain = domain_fn() if callable(domain_fn) else None
    if domain is None:
        return None
    pack_key = domain.to_dict().get("lineage", {}).get("knowledgePack", "")
    if "/" not in pack_key:
        return None
    org, bu = pack_key.split("/", 1)
    try:
        from enterprise_knowledge import get_store
        return get_store().get(org, bu)
    except Exception:
        return None


def _concept_by_text(name: str, pack: KnowledgePack | None) -> Concept | None:
    """Direct ontology lookup by concept id / display name / alias — NOT gated on the metric being
    elevated to a formal KPI in ``kpis.json``. Many authored concepts (e.g. HR's ``payroll_cost`` —
    a ``kpi_dependency_graph`` node and an ontology concept, but not itself a ``kpis.json`` entry)
    are exactly the metrics EBRE most needs to reason about, so this is a real fallback, not a
    cosmetic one."""
    if not name or pack is None:
        return None
    key = name.strip().lower()
    key_snake = key.replace(" ", "_")
    if key_snake in pack.concepts:
        return pack.concepts[key_snake]
    for concept in pack.concepts.values():
        if concept.name.lower() == key:
            return concept
    for concept in pack.concepts.values():
        if key in (a.lower() for a in concept.aliases):
            return concept
    return None


def resolve_concept(name: str, adapter) -> Concept | None:
    """The authored ontology ``Concept`` for a metric name (Finding.column, Driver.metric, Risk.metric,
    Recommendation.metric, or a headline metric string) — or ``None`` when unauthored/adapter
    unavailable.

    Two-tier lookup: first ``executive_metric_intelligence.classifier._authored_concept`` (the same
    KPI-gated join the headline gate itself uses — reused, not duplicated); when that lookup finds
    nothing (the metric is an authored ontology concept but not itself a formal ``kpis.json`` KPI),
    falls back to a direct ontology lookup (:func:`_concept_by_text`) by id/name/alias — EBRE reasons
    over the CONCEPT layer (importance/role/polarity/related), which is a strict superset of the KPI
    layer."""
    if not name or adapter is None:
        return None
    concept = None
    try:
        from executive_metric_intelligence.classifier import _authored_concept
        _kpi, concept = _authored_concept(name, adapter)
    except Exception:
        concept = None
    if concept is not None:
        return concept
    return _concept_by_text(name, pack_for(adapter))


def dependency_graph(adapter) -> dict[str, list[str]]:
    """The resolved pack's authored ``kpi_dependency_graph`` (concept_id -> [related concept_ids]),
    the SAME authored relationships ``business_plausibility.causality`` activated as Ruleset 8 in
    v2.0 — reused here as the causal substrate, not re-authored."""
    pack = pack_for(adapter)
    if pack is None:
        return {}
    graph = pack.narratives.get("kpi_dependency_graph") or {}
    return {str(k): [str(v) for v in vs] for k, vs in graph.items()}


def domain_name(adapter) -> str:
    pack = pack_for(adapter)
    return pack.domain if pack is not None else ""


def _normalize(text: str) -> str:
    return (text or "").strip().lower().replace("_", " ")


def _matches(finding, name: str, concept: Concept | None) -> bool:
    """Whether ``finding`` is about ``name`` (a possibly display-form string like a Concept's own
    ``name``) — compared against the finding's raw column AND, when the concept resolved, its id
    and every authored alias too, all underscore/case-normalized. A concept's display name
    ("Attrition Rate") and its raw column/concept_id ("employee_attrition_rate") are NOT the same
    string, so id/alias matching is not optional — it is the common case for multi-word KPIs."""
    col = _normalize(getattr(finding, "column", ""))
    name_norm = _normalize(name)
    if col and name_norm and col == name_norm:
        return True
    if concept is not None:
        candidates = {_normalize(concept.id), _normalize(concept.name),
                      *(_normalize(a) for a in concept.aliases)}
        if col and col in candidates:
            return True
        title = (getattr(finding, "title", "") or "").lower()
        detail = (getattr(finding, "detail", "") or "").lower()
        cname = concept.name.lower()
        if cname and (cname in title or cname in detail):
            return True
    return False


def observed_move(name: str, bundle, adapter=None) -> tuple[str, float | None]:
    """("up"|"down"|"flat", magnitude_pct|None) for ``name`` from the SAME ``bundle.findings`` every
    narrative surface reads — never a second, independent trend computation. "flat" when no
    kpi_move/signal finding names this metric (honest absence, not a fabricated zero).

    ``kpi_move`` findings carry a raw-direction severity (``narrative_planner``'s own
    ``sev = "positive" if pct > 1 else "negative" if pct < -1``) — severity is authoritative there.
    ``signal``/``forecast`` findings carry a business-QUALITY severity instead (e.g. a
    "decline_risk" SEGMENT is "negative" regardless of whether the metric itself rose or fell) —
    for those, the raw magnitude sign is authoritative, severity only as a fallback."""
    findings = getattr(bundle, "findings", None) or []
    concept = resolve_concept(name, adapter)
    candidates = [f for f in findings if getattr(f, "kind", "") in ("kpi_move", "signal", "forecast")
                  and _matches(f, name, concept)]
    if not candidates:
        return "flat", None
    f = next((c for c in candidates if getattr(c, "kind", "") == "kpi_move"), candidates[0])
    mag = getattr(f, "magnitude_pct", None)
    severity = (getattr(f, "severity", "") or "").lower()

    if getattr(f, "kind", "") != "kpi_move" and mag is not None:
        return ("up" if mag > 0 else "down" if mag < 0 else "flat"), mag
    if severity == "positive":
        return "up", mag
    if severity == "negative":
        return "down", mag
    if mag is not None:
        return ("up" if mag > 0 else "down" if mag < 0 else "flat"), mag
    return "flat", None


def better_direction(concept: Concept | None) -> str | None:
    """"up" if higher_is_better, "down" if lower_is_better, None if neutral/unauthored."""
    if concept is None:
        return None
    if concept.polarity == "higher_is_better":
        return "up"
    if concept.polarity == "lower_is_better":
        return "down"
    return None


def is_improving(name: str, bundle, adapter=None) -> bool | None:
    """True/False when both the observed move and the concept's polarity are known; None (honest
    unknown) otherwise — never guessed."""
    concept = resolve_concept(name, adapter)
    better = better_direction(concept)
    if better is None:
        return None
    move, _ = observed_move(name, bundle, adapter)
    if move == "flat":
        return None
    return move == better
