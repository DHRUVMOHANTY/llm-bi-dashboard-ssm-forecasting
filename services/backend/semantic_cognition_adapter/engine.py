"""
The business findings engine (Phase 20.5, slices 1–2).

Runs a small, deterministic battery of semantic queries through the runtime engine
and turns the results into ranked :class:`Finding` objects — the SAME type the
narrative planner already consumes, so cognition stays a single path.

The reasoning is **cross-entity** (Revenue by Region joins fact→dimension automatically)
and **metric-aware** — the cardinal rule the spec demands ("no naive aggregation
assumptions"):

  * additive measure × dimension → *concentration / leader* finding (who drives the
    total, and how concentrated it is) — valid because the measure sums.
  * non-additive (ratio) measure × dimension → *spread* finding (best vs worst segment)
    — because you cannot sum or total a ratio, only compare recomposed values.

Everything routes through the cache-backed engine, so repeated reasoning is cheap.
"""

from __future__ import annotations

from data_connectors.models import ConnectionConfig
from metric_engine.models import Additivity
from query_planner import OrderBy, QuerySpec, SortDir
from runtime_query_engine import default_engine
from schema_assembler.narrative_planner import Finding, _score, select_archetype

from .models import ExploredQuery, FindingBundle, FindingDTO
from .selectors import focus_dimensions, focus_measures, primary_time_dimension

# Bounds keep reasoning deterministic and within the latency/cache budget.
_MAX_MEASURES = 3
_MAX_DIMENSIONS = 3
_MIN_TREND_POINTS = 4


def derive_findings(
    config: ConnectionConfig,
    *,
    time_grain: str = "month",
    max_measures: int = _MAX_MEASURES,
    max_dimensions: int = _MAX_DIMENSIONS,
) -> FindingBundle:
    """Derive ranked business findings for a connected source via the semantic runtime."""
    bundle = default_engine.get_bundle(config)
    model, catalog = bundle.model, bundle.catalog

    measures = focus_measures(model, catalog, max_measures)
    # Phase 34 — technical-column gate (the SAME validator insight_graph.engine uses):
    # a Milliseconds / Bytes / *Id column must never become a finding's metric.
    measures = [m for m in measures if not _is_technical(m)]

    # Always explore the top health ratio (Margin %) even if importance ranking pushed it
    # past the measure cap — a ratio yields a SPREAD finding that drives margin narratives.
    from metric_intelligence import build_metric_ranking
    from metric_intelligence.models import MetricRole
    ranking = build_metric_ranking(model, catalog)
    top_ratio = next((p.name for p in sorted(ranking.profiles, key=lambda p: -p.importance_score)
                      if p.role is MetricRole.RATIO), None)
    if top_ratio and not _is_technical(top_ratio) and top_ratio not in measures:
        measures = [*measures, top_ratio]

    dimensions = focus_dimensions(model, max_dimensions)
    # Phase 34 — a technical column must never be a segmentation dimension either.
    dimensions = [d for d in dimensions if not _is_technical(d)]
    time_dim = primary_time_dimension(model)

    findings: list[Finding] = []
    explored: list[ExploredQuery] = []

    for rank, mname in enumerate(measures, start=1):
        mdef = catalog.get(mname)
        additive = mdef is not None and mdef.additivity is Additivity.FULLY_ADDITIVE
        fmt = mdef.format_hint if mdef else "number"

        if time_dim:
            # Prefer a semantic time signal ("Revenue grew 10.5% YoY"); fall back to the
            # half-vs-half trend only when no period comparison is available (Phase 22 s6).
            f = (_time_signal_finding(config, mname, rank)
                 or _trend_finding(config, mname, time_dim, time_grain, additive, fmt, rank))
            explored.append(ExploredQuery(measure=mname, dimension=time_dim,
                                          time_grain=time_grain, purpose="trend"))
            if f:
                findings.append(f)

        for dname in dimensions:
            f = _segment_finding(config, mname, dname, additive, fmt, rank)
            explored.append(ExploredQuery(measure=mname, dimension=dname, purpose="segment"))
            if f:
                findings.append(f)

    # Forecastability seam (connector-backed forecasting is the next slice).
    if time_dim and measures:
        findings.append(_forecastable_finding(measures[0], time_dim))

    # Phase 34 — Trust gate: every finding passes through the SAME validators the legacy
    # path (insight_graph.engine) applies. Drop technical-column findings and any whose
    # assembled text still names a null entity that slipped past member cleaning. With the
    # bogus "None accounts for 98%" finding removed here, polarity/archetype selection
    # (select_archetype below) sees the real signal instead of a phantom positive.
    findings = [f for f in findings
                if not _is_technical(f.column) and _finding_text_clean(f)]

    # Weight findings by metric importance (Phase 22 slice 2): a Revenue anomaly must
    # outrank a Quantity anomaly, a Margin move an inventory fluctuation. Role-based.
    for f in findings:
        f.score *= 0.5 + ranking.score(f.column) / 100.0

    ranked = _dedupe_and_rank(findings)
    archetype = select_archetype(ranked, None)

    from narrative_polarity import classify_polarity
    polarity = classify_polarity(ranked)

    return FindingBundle(
        source_name=model.name,
        findings=[_to_dto(f) for f in ranked],
        archetype=archetype.id if archetype else None,
        polarity=polarity,
        explored=explored,
        measures_considered=measures,
        dimensions_considered=dimensions,
        time_dimension=time_dim,
    )


# ── semantic time signal (Phase 22 slice 6) ───────────────────────────────────────

def _time_signal_finding(config, mname: str, rank: int) -> Finding | None:
    """A trend finding phrased from the headline period comparison (YoY/QoQ/MoM)."""
    from time_intelligence import best_time_signal  # lazy import avoids a package cycle

    sig = best_time_signal(config, mname)
    if sig is None or sig.delta_pct is None:
        return None
    pct = sig.delta_pct
    sev = "positive" if pct > 1 else ("negative" if pct < -1 else "info")
    detail = sig.phrase()
    if sig.acceleration in ("accelerating", "decelerating"):
        detail += f" — and {sig.acceleration}"
    return Finding(
        kind="kpi_move", column=mname,
        title=f"{mname} {sig.direction} {abs(pct):.1f}% {sig.period_label}",
        detail=detail + ".", severity=sev,
        score=_score(pct, confidence=0.9, kpi_rank=rank),
        magnitude_pct=pct, value_raw=sig.current,
        source={"entity": None, "dimension": sig.time_dimension})


# ── trend (metric-aware) ──────────────────────────────────────────────────────────

def _trend_finding(config, mname, time_name, grain, additive, fmt, rank) -> Finding | None:
    spec = QuerySpec(
        measures=[mname], dimensions=[time_name], time_grain=grain,
        order_by=[OrderBy(field=time_name, direction=SortDir.ASC)],
    )
    res = _safe_run(config, spec)
    if res is None:
        return None
    # Phase 34 — drop null-like time buckets so a "None" period can't enter the trend.
    series = [(str(r.get(time_name)), r.get(mname)) for r in res.rows
              if r.get(mname) is not None and _member_ok(r.get(time_name))]
    if len(series) < _MIN_TREND_POINTS:
        return None
    series.sort(key=lambda x: x[0])
    vals = [float(v) for _, v in series]

    half = len(vals) // 2
    first = _avg(vals[:half])
    second = _avg(vals[half:])
    if first == 0:
        return None
    pct = (second - first) / abs(first) * 100.0
    direction = "up" if pct > 0 else ("down" if pct < 0 else "flat")
    sev = "positive" if pct > 1 else ("negative" if pct < -1 else "info")
    return Finding(
        kind="kpi_move", column=mname,
        title=f"{mname} {direction} {abs(pct):.1f}%",
        detail=f"{mname} moved {pct:+.1f}% over the period "
               f"({'per-period totals' if additive else 'average rate'}; latest {_fmt(vals[-1], fmt)}).",
        severity=sev,
        score=_score(pct, confidence=0.85, kpi_rank=rank),
        magnitude_pct=pct, value_raw=vals[-1], source={"entity": None, "dimension": time_name},
    )


# ── segment (metric-aware: concentration for additive, spread for ratio) ───────────

def _segment_finding(config, mname, dname, additive, fmt, rank) -> Finding | None:
    spec = QuerySpec(
        measures=[mname], dimensions=[dname],
        order_by=[OrderBy(field=mname, direction=SortDir.DESC)],
    )
    res = _safe_run(config, spec)
    if res is None:
        return None
    # Coerce measure values to float: Postgres returns numeric/money columns as decimal.Decimal,
    # which raises "Decimal * float" in the share/spread math below. float() also normalizes int
    # and numeric strings; non-numeric values are dropped rather than crashing the finding.
    rows = []
    for r in res.rows:
        v = r.get(mname)
        if v is None:
            continue
        try:
            rows.append((r.get(dname), float(v)))
        except (TypeError, ValueError):
            continue
    if len(rows) < 2:
        return None
    rows.sort(key=lambda x: x[1], reverse=True)
    # Phase 34 — Entity-quality gate (Phase 33.1, the same validator the legacy path uses):
    # strip null-like members ("None", "n/a", "0", …) BEFORE ranking, and reject the finding
    # outright if the leader is null-like or null members dominate the total. This is what
    # stops "None accounts for 98% of Revenue" reaching the dashboard, deck, and memo.
    rows, rejected = _clean_members(dname, rows)
    if rejected or len(rows) < 2:
        return None
    top_label, top_val = rows[0]
    bottom_label, bottom_val = rows[-1]

    # FIX 5 — impossible partition: a distinct-count measure cannot have a subgroup whose count
    # meets or exceeds the whole population — that means the per-segment counts overlap and are
    # NOT a true partition. Reject rather than render "93 of 93 customers in one city".
    if _is_count_measure(mname):
        pop = _population_total(config, mname)
        if pop and top_val >= pop * 0.999:
            return None

    # FIX 1 — a per-unit average has no executive value as a cross-segment spread ($401/unit in
    # Wyoming vs $30 in North Dakota is sampling noise, not a finding).
    if not additive and _is_per_unit_avg(mname):
        return None

    # FIX 1 — small-sample guard: a spread driven by thinly-populated extremes is noise. Require
    # both extreme members to clear a minimum support before promoting the spread.
    if not additive and not _members_have_support(config, mname, dname, [top_label, bottom_label]):
        return None

    if additive:
        total = sum(v for _, v in rows)
        if total <= 0:
            return None
        share = top_val / total * 100.0
        # Concentration as the magnitude — a single segment owning ≥50% is a real signal.
        return Finding(
            kind="signal", column=mname,
            title=f"{mname} led by {top_label} ({share:.0f}%)",
            detail=f"{top_label} accounts for {share:.0f}% of {mname} "
                   f"({_fmt(top_val, fmt)} of {_fmt(total, fmt)}); lowest is {bottom_label} "
                   f"({_fmt(bottom_val, fmt)}).",
            severity="positive" if share >= 50 else "info",
            score=_score(share, confidence=0.8, kpi_rank=rank),
            magnitude_pct=share, signal_type="top_performer",
            source={"entity": None, "dimension": dname},
        )
    # Ratio / non-additive: report SPREAD, never a total.
    if top_val == 0:
        return None
    spread = (top_val - bottom_val) / abs(top_val) * 100.0
    return Finding(
        kind="signal", column=mname,
        title=f"{mname} varies across {dname}",
        detail=f"{mname} ranges from {_fmt(top_val, fmt)} in {top_label} to "
               f"{_fmt(bottom_val, fmt)} in {bottom_label} — a {spread:.0f}% spread worth investigating.",
        severity="warning" if spread >= 30 else "info",
        score=_score(spread, confidence=0.75, kpi_rank=rank),
        magnitude_pct=spread, signal_type="outlier_high",
        source={"entity": None, "dimension": dname},
    )


def _forecastable_finding(mname, time_name) -> Finding:
    return Finding(
        kind="forecast", column=mname,
        title=f"{mname} is forecastable",
        detail=f"{mname} has a clean time spine ({time_name}) — projectable with the SSM forecaster.",
        severity="info",
        score=_score(None, confidence=0.6, kpi_rank=1),
        source={"entity": None, "dimension": time_name},
    )


# ── Phase 34: trust validators (the SAME battery insight_graph.engine applies) ──────
# Each is a graceful no-op if trust_layer is unavailable (ImportError), so the semantic
# runtime keeps working even without the package — exactly like the legacy gate.

def _is_technical(name) -> bool:
    """Phase 33.5 — True if `name` is a technical metadata column that must be blocked."""
    try:
        from trust_layer.column_role_filter import is_technical_column
        return is_technical_column(name or "")
    except ImportError:
        return False


def _is_count_measure(name) -> bool:
    n = (name or "").lower()
    return "count" in n or n.startswith("number of") or n.startswith("# ")


def _is_per_unit_avg(name) -> bool:
    n = (name or "").lower()
    return "per unit" in n and any(w in n for w in ("average", "avg", "value", "price"))


def _population_total(config, mname) -> float | None:
    """The ungrouped total of a measure (the population size for a count). Used to detect a
    subgroup whose count meets/exceeds the whole — a mathematically impossible partition."""
    try:
        res = _safe_run(config, QuerySpec(measures=[mname]))
        if res and res.rows:
            v = res.rows[0].get(mname)
            return float(v) if v is not None else None
    except Exception:
        pass
    return None


_MIN_SEGMENT_SUPPORT = 5   # underlying records a segment needs before its value is trustworthy


def _members_have_support(config, mname, dname, labels) -> bool:
    """True if every named member is backed by at least _MIN_SEGMENT_SUPPORT records — a spread
    between thinly-populated extremes (one $401 order in Wyoming) is noise, not a finding."""
    try:
        from runtime_query_engine.models import QuerySpec as _QS  # same QuerySpec
    except Exception:
        _QS = QuerySpec
    try:
        res = _safe_run(config, _QS(measures=["Record Count"], dimensions=[dname]))
        if not res or not res.rows:
            return True   # can't measure support → don't over-reject
        support = {r.get(dname): r.get("Record Count") for r in res.rows}
        for lab in labels:
            n = support.get(lab)
            if n is not None and n < _MIN_SEGMENT_SUPPORT:
                return False
        return True
    except Exception:
        return True


def _member_ok(value) -> bool:
    """Phase 33.1 — True if `value` is a real business entity (not null-like)."""
    try:
        from trust_layer.entity_quality import check_member
        return check_member(value)
    except ImportError:
        return value is not None


def _clean_members(dname, rows):
    """Phase 33.1 — strip null-like dimension members and decide whether the finding is
    contaminated beyond repair. Returns (clean_rows, rejected). `rows` is a contribution-
    sorted list of (member, value); the cleaned list keeps that order."""
    try:
        from trust_layer.entity_quality import validate_dimension_members
        clean, report = validate_dimension_members(dname, rows)
        if report.dimension_suppressed or report.finding_rejected:
            return [], True
        return clean, False
    except ImportError:
        return rows, False


def _finding_text_clean(f) -> bool:
    """Phase 33.1 — reject a finding whose assembled text still names a null entity
    (belt-and-suspenders for anything that bypassed member cleaning)."""
    try:
        from trust_layer.entity_quality import sanitize_finding_text
        return sanitize_finding_text(f.title) and sanitize_finding_text(f.detail)
    except ImportError:
        return True


# ── helpers ───────────────────────────────────────────────────────────────────────

def _safe_run(config, spec):
    try:
        return default_engine.run(config, spec)
    except Exception:
        return None


def _dedupe_and_rank(findings: list[Finding]) -> list[Finding]:
    # Keep the best finding per (kind, column, dimension) so one measure can't flood
    # the narrative, but allow a measure to contribute both a trend and a segment lead.
    best: dict[tuple, Finding] = {}
    for f in findings:
        dim = f.source.get("dimension") if isinstance(f.source, dict) else None
        key = (f.kind, f.column, dim)
        cur = best.get(key)
        if cur is None or f.score > cur.score:
            best[key] = f
    return sorted(best.values(), key=lambda f: f.score, reverse=True)


def _to_dto(f: Finding) -> FindingDTO:
    src = f.source if isinstance(f.source, dict) else {}
    return FindingDTO(
        kind=f.kind, column=f.column, title=f.title, detail=f.detail,
        severity=f.severity, score=f.score, magnitude_pct=f.magnitude_pct,
        value_raw=f.value_raw, signal_type=f.signal_type,
        entity=src.get("entity"), dimension=src.get("dimension"),
    )


def _avg(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _fmt(value: float, fmt: str) -> str:
    if value is None:
        return "n/a"
    if fmt == "currency":
        return f"${value:,.0f}" if abs(value) >= 100 else f"${value:,.2f}"
    if fmt == "percent":
        return f"{value * 100:.1f}%" if abs(value) <= 5 else f"{value:.1f}%"
    if abs(value) >= 1000:
        return f"{value:,.0f}"
    return f"{value:,.2f}".rstrip("0").rstrip(".")
