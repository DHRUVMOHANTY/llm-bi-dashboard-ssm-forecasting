"""
Ruleset 1 — Executive Metric Hierarchy (Phase 67A).

``classify_metric()`` assigns every candidate metric to exactly one of five classes. It reuses
two already-authored signals rather than inventing a new scoring model:

  * Enterprise Knowledge's own per-concept ``importance`` (0-1) and ``concept_role`` — authored in
    every pack's ``ontology.json`` since Phase 48B, already the platform's own judgment of how much
    a concept matters (Attrition Rate 0.85, Payroll Cost 0.65, Customer Acquisition Cost 0.85 despite
    being cost-role — verified by direct inspection of 4+ packs before writing this module).
  * Metric Intelligence's ``MetricProfile`` (Phase 22) — the existing statistical/business-rule
    tier (1-4) used as the fallback signal when no EKL pack resolves at all (Ruleset 2's "strongly
    supported by business rules" clause), and as the source of the vanity-count/structural signal
    Phase 42's own FIX 5 already computes.

Ruleset 2 (Metric Promotion) is implemented as this function's own priority order: a candidate can
only reach EXECUTIVE/BUSINESS by (a) resolving to an authored EKL KPI, or (b) metric_intelligence's
own tier-1/tier-2 business-rule signal (no authored pack). There is currently no code path that
passes an explicit user-requested metric into this classifier — that promotion condition is a
documented no-op until a caller exists (never fabricated).
"""

from __future__ import annotations

from .models import MetricClass, MetricClassification

try:
    from business_plausibility.constraints import find_authored_kpi
except Exception:                                                     # pragma: no cover
    def find_authored_kpi(metric, adapter):
        return None

# Ruleset 1 example: "Missing Values" — data-quality/QA metrics. None of these reach the figure
# registry today (they live in trust_layer/qa_engine, a separate surface), but the guard is kept
# name-based and adapter-free so it holds even as the pipeline evolves.
_TECHNICAL_TOKENS = (
    "missing value", "missing values", "null rate", "null count", "duplicate rate",
    "duplicate count", "error rate", "data quality", "completeness score", "data completeness",
)

# Ruleset 1 example: "Record Count". Row/reference cardinality — never a business KPI on its own.
_STRUCTURAL_TOKENS = (
    "record count", "row count", "rowcount", "primary key", "surrogate key",
)
_ID_SUFFIXES = ("id", "key", "code", "uuid", "guid")

_COST_ROLE = "cost"
_EXEC_IMPORTANCE = 0.75          # >= : EXECUTIVE (non-cost). Matches Attrition/Retention (0.85),
#                                   Engagement (0.8), OTIF (0.85), Cash Flow (0.8), Margin (0.75+).
_BUSINESS_IMPORTANCE = 0.55      # >= : BUSINESS (non-cost); below it, OPERATIONAL.
_COST_EXEC_IMPORTANCE = 0.80     # cost-role concepts need elite authored importance to reach
#                                   EXECUTIVE (Customer Acquisition Cost 0.85) — see _authored_class.


def _name_has(name: str, tokens: tuple) -> bool:
    n = " " + (name or "").lower().strip() + " "
    return any((" " + t + " ") in n or n.strip() == t for t in tokens)


def _is_id_like(name: str) -> bool:
    n = (name or "").lower().strip().replace("-", "_")
    parts = n.split("_")
    return bool(parts) and parts[-1] in _ID_SUFFIXES and len(parts) > 1


def _authored_concept(name: str, adapter):
    """(kpi, concept) for ``name`` — the authored ``BusinessKPIContext`` (Phase 54B) and its
    ontology ``Concept`` (importance/concept_role), or ``(None, None)`` when unauthored.

    Joins two already-public lookups rather than adding a third copy of the two-pass KPI-name
    resolution: ``business_plausibility.find_authored_kpi`` (Phase 66B) for the KPI record, and
    ``enterprise_knowledge``'s pack store for the concept the KPI's ``concept_id`` points at.
    """
    kpi = find_authored_kpi(name, adapter)
    if kpi is None or not getattr(kpi, "concept_id", None):
        return kpi, None
    domain_fn = getattr(adapter, "business_domain", None)
    domain = domain_fn() if callable(domain_fn) else None
    pack_key = domain.to_dict().get("lineage", {}).get("knowledgePack", "") if domain is not None else ""
    if "/" not in pack_key:
        return kpi, None
    org, bu = pack_key.split("/", 1)
    try:
        from enterprise_knowledge import get_store
        pack = get_store().get(org, bu)
    except Exception:
        pack = None
    concept = pack.concepts.get(kpi.concept_id) if pack is not None else None
    return kpi, concept


def _is_vanity_profile(profile) -> bool:
    """A non-core ``COUNT_DISTINCT`` metric_intelligence already demoted to tier 3 (Phase 42 FIX
    5) — reference/structural cardinality (Circuit, Language, Territory…), never a business KPI.
    A plain ``COUNT`` (Record Count) is NOT caught here — metric_intelligence deliberately keeps it
    a "legitimate activity count" at tier 2; the name-pattern check above is what classifies it
    Structural, matching Ruleset 1's own named example."""
    try:
        from metric_intelligence.models import MetricRole
    except Exception:
        return False
    return profile is not None and profile.role is MetricRole.COUNT and profile.tier == 3


def classify_metric(name: str, profile=None, adapter=None) -> MetricClassification:
    """One of five classes, in priority order:

    1. Technical — data-quality/QA name pattern.
    2. Structural — row-count/identifier name pattern, or metric_intelligence's own vanity-count
       demotion. Checked before any EKL lookup: a structural metric is structural regardless of
       what an (unlikely) coincidental pack authoring might say.
    3. Authored EKL KPI — importance-threshold class, with a dedicated cost-role rule (Ruleset 4's
       own examples show cost-role metrics are usually Operational — Payroll Cost 0.65 — except an
       elite unit-economics cost concept like Customer Acquisition Cost, 0.85, which is a genuine
       headline for its domain).
    4. No EKL authoring — metric_intelligence's own tier, but (v2.0) only a ``DERIVED_STRATEGIC``
       tier-1 role auto-promotes to Executive; a raw currency/volume/count tier-1 fact needs
       authoring to reach Executive and is Business instead (Ruleset 2's "strongly supported by
       business rules" clause, tightened so an unauthored cost metric can't outrank an authored
       ratio KPI).
    5. Neither — Operational (never Structural/Technical without positive evidence).
    """
    lname = (name or "").strip()

    if _name_has(lname, _TECHNICAL_TOKENS):
        return MetricClassification(name, MetricClass.TECHNICAL,
                                     ("name matches a technical/data-quality metric pattern",))

    if _name_has(lname, _STRUCTURAL_TOKENS) or _is_id_like(lname):
        return MetricClassification(name, MetricClass.STRUCTURAL,
                                     ("name matches a structural row-count/identifier pattern",))

    if _is_vanity_profile(profile):
        return MetricClassification(
            name, MetricClass.STRUCTURAL,
            ("a non-core reference cardinality (metric_intelligence vanity-count demotion, "
             "Phase 42 FIX 5)",))

    kpi, concept = _authored_concept(name, adapter)
    if kpi is not None and concept is not None:
        importance = concept.importance
        role = concept.concept_role
        if role == _COST_ROLE:
            if importance >= _COST_EXEC_IMPORTANCE:
                return MetricClassification(name, MetricClass.EXECUTIVE, (
                    f"authored EKL cost-role KPI at elite importance {importance:.2f} "
                    f"(>= {_COST_EXEC_IMPORTANCE}) — a genuine unit-economics headline",))
            return MetricClassification(name, MetricClass.OPERATIONAL, (
                f"authored EKL cost-role KPI at importance {importance:.2f} — a cost input is "
                f"operational unless elite (>= {_COST_EXEC_IMPORTANCE})",))
        if importance >= _EXEC_IMPORTANCE:
            return MetricClassification(name, MetricClass.EXECUTIVE, (
                f"authored EKL KPI ({role}) at importance {importance:.2f} "
                f"(>= {_EXEC_IMPORTANCE})",))
        if importance >= _BUSINESS_IMPORTANCE:
            return MetricClassification(name, MetricClass.BUSINESS, (
                f"authored EKL KPI ({role}) at importance {importance:.2f} "
                f"(>= {_BUSINESS_IMPORTANCE})",))
        return MetricClassification(name, MetricClass.OPERATIONAL, (
            f"authored EKL KPI ({role}) at importance {importance:.2f} "
            f"(< {_BUSINESS_IMPORTANCE})",))

    if kpi is not None:
        # Authored KPI resolved but its ontology concept couldn't be loaded (store mismatch, or
        # the KPI's concept_id doesn't resolve to a concept — both defensive, not expected on any
        # live pack). Still "authored by EKL" (Ruleset 2) — never Structural — but with no
        # importance signal to place it Executive, a safe middle default.
        return MetricClassification(name, MetricClass.BUSINESS,
                                     ("authored EKL KPI (concept importance unavailable)",))

    if profile is not None:
        tier = getattr(profile, "tier", None)
        role = getattr(profile, "role", None)
        # v2.0 Task 1/2 — found live: ``metric_intelligence``'s own tier table gives a raw
        # currency-additive fact (Payroll Cost, any cost/spend measure) the SAME tier-1 as a
        # genuinely strategic derived measure (Revenue, Margin) — additivity/format-hint alone,
        # no business signal. Promoting ANY tier-1 metric straight to EXECUTIVE here let an
        # unauthored cost metric outrank an authored, high-importance ratio KPI (Attrition Rate,
        # OEE) whenever no EKL pack resolved it (e.g. the adapter unavailable). Only
        # ``DERIVED_STRATEGIC`` — metric_intelligence's OWN "this is a computed strategic
        # measure" signal (Revenue/Margin-style, already the highest score band) — still
        # auto-promotes; every other tier-1 role (currency-additive, count, volume) now needs
        # authoring to reach Executive, matching branch 3's own burden of proof.
        try:
            from metric_intelligence.models import MetricRole
            is_derived_strategic = role is MetricRole.DERIVED_STRATEGIC
        except Exception:                                             # pragma: no cover
            is_derived_strategic = False
        if tier == 1 and is_derived_strategic:
            return MetricClassification(name, MetricClass.EXECUTIVE, (
                "no authored EKL KPI; metric_intelligence flagged this derived-strategic "
                "(its own highest-confidence 'genuinely strategic' signal — Ruleset 2's "
                "'strongly supported by business rules')",))
        if tier == 1:
            return MetricClassification(name, MetricClass.BUSINESS, (
                "no authored EKL KPI; metric_intelligence tier-1 but not derived-strategic — a "
                "raw currency/volume additive fact is Business, not Executive, until authored",))
        if tier == 2:
            return MetricClassification(name, MetricClass.BUSINESS,
                                         ("no authored EKL KPI; metric_intelligence tier-2",))
        return MetricClassification(name, MetricClass.OPERATIONAL,
                                     ("no authored EKL KPI; metric_intelligence tier >= 3",))

    return MetricClassification(name, MetricClass.OPERATIONAL,
                                 ("no authored EKL KPI and no metric profile available",))
