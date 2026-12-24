"""
Phase 35 — Entity Root Cause engine (orchestrator).

Interpretation layer ON TOP of the existing semantic runtime. It does not change any
analytics; it asks the runtime "metric by <dimension> by year", then INTERPRETS the result
into entity-level explanations — gated, at every step, by the stability guard so it never
fabricates a cause the data doesn't support.

Order of reasoning (deliberate):
  1. Stasis first — is the real story "no growth engine" rather than a movement?
  2. Entity attribution across the model's dimensions (Country, Genre, City, …).
  3. A causal chain ONLY from a concentrated attribution; otherwise an honest "diffuse /
     insufficient evidence" chain.
  4. Opportunity + entity-specific recommendations, each evidence-backed or omitted.

Connector-agnostic: everything runs through the runtime (SQLite / CSV / Postgres / …).
"""
from __future__ import annotations

from .attribution import attribute
from .models import (
    AttributionResult, EntityCause, EntityOpportunity, EntityRootCause,
    GrowthStasisFinding, RootCauseChain,
)
from .stasis import detect_stasis

_MAX_DIMS = 4


def _member_ok(v) -> bool:
    try:
        from trust_layer.entity_quality import check_member
        return check_member(v)
    except ImportError:
        return v is not None


def _year_series(config, metric: str, time_dim: str) -> list[float]:
    from query_planner import OrderBy, QuerySpec, SortDir
    from runtime_query_engine import default_engine
    spec = QuerySpec(measures=[metric], dimensions=[time_dim], time_grain="year",
                     order_by=[OrderBy(field=time_dim, direction=SortDir.ASC)])
    try:
        res = default_engine.run(config, spec)
    except Exception:
        return []
    out: dict[str, float] = {}
    for r in res.rows:
        yr = str(r.get(time_dim))[:4]
        v = r.get(metric)
        if v is not None:
            out[yr] = out.get(yr, 0.0) + float(v)
    return [out[y] for y in sorted(out)]


def _member_periods(config, metric: str, dim: str, time_dim: str):
    """Return (prev_map, cur_map, (prev_year, cur_year)) — metric by member for the two
    latest years. Null-like members are dropped (entity-quality)."""
    from query_planner import QuerySpec
    from runtime_query_engine import default_engine
    spec = QuerySpec(measures=[metric], dimensions=[dim, time_dim], time_grain="year")
    try:
        res = default_engine.run(config, spec)
    except Exception:
        return None
    periods: dict[str, dict[str, float]] = {}
    for r in res.rows:
        mem, v = r.get(dim), r.get(metric)
        if v is None or not _member_ok(mem):
            continue
        yr = str(r.get(time_dim))[:4]
        periods.setdefault(yr, {})[str(mem)] = periods.get(yr, {}).get(str(mem), 0.0) + float(v)
    years = sorted(periods)
    if len(years) < 2:
        return None
    return periods[years[-2]], periods[years[-1]], (years[-2], years[-1])


def analyze_root_cause(config, metric: str, *, dimensions: list[str] | None = None,
                       time_dim: str | None = None) -> EntityRootCause:
    """Produce the honest entity-level root-cause package for one metric."""
    from semantic_cognition_adapter.selectors import (
        focus_dimensions, primary_time_dimension,
    )
    from runtime_query_engine import default_engine

    bundle = default_engine.get_bundle(config)
    model = bundle.model
    time_dim = time_dim or primary_time_dimension(model)
    dims = dimensions or focus_dimensions(model, _MAX_DIMS)

    rc = EntityRootCause(metric=metric, stasis=None)

    # 1. stasis
    series = _year_series(config, metric, time_dim) if time_dim else []
    stasis = detect_stasis(series, unit=metric) if series else None
    rc.stasis = stasis

    # 2. attribution per dimension
    attributions: list[AttributionResult] = []
    for dim in dims:
        if time_dim and dim == time_dim:
            continue
        fetched = _member_periods(config, metric, dim, time_dim) if time_dim else None
        if not fetched:
            continue
        prev, cur, _ = fetched
        attributions.append(attribute(metric, dim, prev, cur))
    rc.attributions = attributions

    # 3. causal chain — concentrated only; else honest
    rc.chain = _build_chain(metric, stasis, attributions)

    # 4. opportunity + 5. recommendations
    rc.opportunities = _opportunities(attributions)
    rc.recommendations = _recommendations(metric, stasis, attributions, rc.opportunities)
    rc.headline = _headline(metric, stasis, attributions)
    return rc


# ── helpers ─────────────────────────────────────────────────────────────────────

def _concentrated(attributions: list[AttributionResult]) -> AttributionResult | None:
    conc = [a for a in attributions if a.stability == "concentrated"]
    return max(conc, key=lambda a: a.confidence) if conc else None


def _build_chain(metric, stasis, attributions) -> RootCauseChain:
    if stasis and stasis.is_stasis:
        return RootCauseChain(
            observation=stasis.headline,
            causes=[], business_impact=(
                f"The forecast extends a plateau, not a decline — the strategic gap is the "
                f"absence of a compounding growth driver, not a single failing segment."),
            confidence=stasis.confidence, evidence_sufficient=True)

    conc = _concentrated(attributions)
    if conc is not None:
        lead = conc.top_movers[0]
        cause = EntityCause(
            entity=lead.member, dimension=conc.dimension,
            behavior=(f"{'fell' if lead.delta < 0 else 'rose'} "
                      f"{abs(lead.delta):,.2f}"
                      + (f" ({lead.pct_change:+.0f}%)" if lead.pct_change is not None else "")),
            metric=metric,
            contribution=f"{lead.share_of_gross:.0%} of gross {metric} movement",
            confidence=conc.confidence)
        return RootCauseChain(
            observation=f"{metric} moved {conc.net_delta:+,.2f} across {conc.dimension}.",
            causes=[cause],
            business_impact=(f"{lead.member} is the single largest contributor to the change "
                             f"in {metric}."),
            confidence=conc.confidence, evidence_sufficient=True)

    # diffuse / offsetting / below_noise → honest insufficiency
    note = attributions[0].note if attributions else "No dimensional attribution available."
    return RootCauseChain(
        observation=f"{metric} change is not attributable to a single entity.",
        causes=[], business_impact=note, confidence=0.3, evidence_sufficient=False)


def _opportunities(attributions) -> list[EntityOpportunity]:
    out: list[EntityOpportunity] = []
    # Fastest-growing — but only on a MATERIAL base. A $1→$16 blip (1500%) is one customer,
    # not an opportunity; require the member to be a non-trivial share of BOTH period totals.
    _MIN_BASE_SHARE = 0.02
    # A member that clears inclusion but is still a SMALL share of the result is "rapid growth
    # from a small base", NOT a material opportunity — % inflation (10→29 = +190%) must not let
    # it dominate executive recommendations. Reframe + lower confidence below this share.
    _MATERIAL_SHARE = 0.05
    best = None
    for a in attributions:
        for m in a.members:
            if (m.direction == "improving" and m.pct_change is not None
                    and a.prev_total > 0 and a.current_total > 0
                    and m.prev >= _MIN_BASE_SHARE * a.prev_total
                    and m.current >= _MIN_BASE_SHARE * a.current_total):
                if best is None or m.pct_change > best[0]:
                    best = (m.pct_change, m, a.dimension, a.current_total, a.prev_total)
    if best:
        pct, m, dim, cur_total, prev_total = best
        # Materiality is judged on BOTH the prior base (the denominator the % is computed from)
        # and the current share. A +190% move off a 2%-of-total base ($9.90→$28.71) is percentage
        # inflation from a small base, not a material opportunity.
        prev_share = m.prev / prev_total if prev_total else 0.0
        cur_share = m.current / cur_total if cur_total else 0.0
        if prev_share >= _MATERIAL_SHARE and cur_share >= _MATERIAL_SHARE:
            evidence = (f"{m.member} grew {pct:+.0f}% ({m.prev:,.0f}→{m.current:,.0f}) — the "
                        f"fastest-growing {dim} member on a material base.")
            conf = 0.6
        else:
            # rapid growth, but immaterial to the overall result — do not promote as material
            evidence = (f"{m.member} grew {pct:+.0f}% ({m.prev:,.0f}→{m.current:,.0f}), but this is "
                        f"rapid growth from a small base ({prev_share:.0%} of the prior {dim} total) — "
                        f"promising to watch, not yet a material opportunity.")
            conf = 0.35
        out.append(EntityOpportunity(
            kind="fastest_growing", entity=m.member, dimension=dim,
            evidence=evidence, confidence=conf))
    # most concentrated (a real structural fact, independent of movement)
    for a in attributions:
        if a.members and a.members[0].current > 0:
            cur_total = a.current_total or 1.0
            share = a.members[0].current / cur_total
            if share >= 0.40:
                out.append(EntityOpportunity(
                    kind="most_concentrated", entity=a.members[0].member, dimension=a.dimension,
                    evidence=f"{a.members[0].member} is {share:.0%} of current {a.metric} by "
                             f"{a.dimension} — concentration risk and a base to defend.",
                    confidence=0.7))
            break
    return out


def _recommendations(metric, stasis, attributions, opportunities) -> list[str]:
    recs: list[str] = []
    if stasis and stasis.is_stasis:
        biggest = None
        for a in attributions:
            if a.members and (biggest is None or a.members[0].current > biggest[0]):
                biggest = (a.members[0].current, a.members[0].member, a.dimension)
        anchor = (f" The largest current base is {biggest[1]} ({biggest[2]}); build a repeatable "
                  f"acquisition motion around it rather than defending a noise-level dip."
                  if biggest else "")
        recs.append(
            f"The priority is not defending a {metric} wiggle but building a durable growth "
            f"engine — five periods of flat performance show no segment is compounding." + anchor)
    conc = _concentrated(attributions)
    if conc is not None:
        lead = conc.top_movers[0]
        recs.append(
            f"Investigate {lead.member} ({conc.dimension}): it drove {lead.share_of_gross:.0%} "
            f"of the gross {metric} movement ({lead.delta:+,.0f}). Confirm whether the shift is "
            f"structural before reallocating.")
    for o in opportunities:
        if o.kind == "fastest_growing":
            # FIX 3 — a small-base opportunity (low confidence / immaterial) may be monitored or
            # validated, never "expanded". Only a material opportunity earns an expand recommendation.
            if getattr(o, "confidence", 0.0) >= 0.5:
                recs.append(f"Expand on {o.entity} ({o.dimension}) — {o.evidence}")
            else:
                recs.append(f"Monitor and validate {o.entity} ({o.dimension}) with a small pilot "
                            f"before any investment — {o.evidence}")
    if not recs:
        movers = attributions[0].top_movers[:3] if attributions else []
        names = ", ".join(m.member for m in movers) or "no dominant members"
        recs.append(
            f"Evidence does not support a single entity-level intervention for {metric}; the "
            f"movement is broad-based churn ({names}). Monitor before acting.")
    return recs


def _headline(metric, stasis, attributions) -> str:
    if stasis and stasis.is_stasis:
        return stasis.headline
    conc = _concentrated(attributions)
    if conc is not None:
        lead = conc.top_movers[0]
        return (f"{metric} change is concentrated in {lead.member} ({conc.dimension}), "
                f"{lead.share_of_gross:.0%} of gross movement.")
    if attributions:
        return (f"{metric} moved {attributions[0].net_delta:+,.2f}, but the change is "
                f"broad-based across {attributions[0].dimension} — no single entity is the cause.")
    return f"{metric}: insufficient dimensional data for an entity-level explanation."
