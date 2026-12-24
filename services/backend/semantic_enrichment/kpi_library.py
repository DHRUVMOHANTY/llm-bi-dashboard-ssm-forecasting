"""
Phase 43C — domain KPI library.

Maps a detected domain to the executive KPIs that domain steers by, expressed as
preferred :class:`ConceptRole`s (best-first). The metric ranking engine reads
:func:`domain_kpi_boost` to nudge a measure's importance when its concept matches the
domain's preferred KPIs — so a marketplace leads with GMV, a league leads with Points.

This only *reinforces* the structural ranking; it never invents a metric or overrides
the fan-trap / catalog guards. A generic (low-confidence) domain returns zero boost.
"""

from __future__ import annotations

# Boost applied to the top preferred concept, decaying for later ones. Sized to break
# ties between same-tier measures without overpowering the catalog/vanity demotions
# (which subtract 30–44 points) — domain preference orders peers, it doesn't rescue junk.
_PRIMARY_BOOST = 14.0
_DECAY = 5.0


def domain_kpi_boost(enrichment: dict | None, measure_name: str) -> float:
    """Importance nudge for ``measure_name`` given the model's enrichment metadata.

    Returns 0.0 when there is no confident domain, the measure has no concept, or the
    concept is not one of the domain's preferred KPIs.
    """
    if not enrichment or not enrichment.get("isConfident"):
        return 0.0
    concept = (enrichment.get("measureConcepts") or {}).get(measure_name)
    if not concept:
        return 0.0
    prefs = enrichment.get("kpiConcepts") or []
    if concept not in prefs:
        return 0.0
    rank = prefs.index(concept)
    return max(_PRIMARY_BOOST - _DECAY * rank, 2.0)


def domain_concept(enrichment: dict | None, measure_name: str) -> str | None:
    if not enrichment:
        return None
    return (enrichment.get("measureConcepts") or {}).get(measure_name)


# Domain → the precise *display label* for that domain's headline revenue KPI. Only used to
# relabel a generically-named total-revenue measure ("Amount", "Revenue") for the card title;
# the underlying metric key is unchanged, so recompute/keying/governance are untouched.
_DOMAIN_REVENUE_LABEL = {
    "marketplace": "GMV",
    "rentals": "Rental Revenue",
    "saas": "Recurring Revenue",
    "hospitality": "Bookings Revenue",
}
# Measure names already precise enough to leave alone per domain (don't override these).
_KEEP_AS_IS = {"gmv", "rental revenue", "recurring revenue", "bookings revenue"}


def domain_revenue_label(enrichment: dict | None, measure_name: str, fmt: str) -> str | None:
    """A domain-precise card title for the headline revenue measure, or None to keep its name.

    Fires only for a confident domain whose revenue term is specific (GMV / Rental Revenue …),
    and only on a TOTAL currency revenue measure (never an average/ratio/price/cost). This is
    display-only: it relabels e.g. DVD ``Amount`` → "Rental Revenue", Olist ``Revenue`` → "GMV".
    """
    if not enrichment or not enrichment.get("isConfident") or fmt != "currency":
        return None
    label = _DOMAIN_REVENUE_LABEL.get(enrichment.get("domain"))
    if not label:
        return None
    nlow = (measure_name or "").lower().strip()
    if nlow in _KEEP_AS_IS or any(x in nlow for x in (
            "average", "avg", "per unit", "per ", "margin", "ratio", "price", "cost", "profit")):
        return None
    if (enrichment.get("measureConcepts") or {}).get(measure_name) != "revenue":
        return None
    return label
