"""
Narrative planning brain for the presentation engine.

This module is the deterministic "consultant" that sits between SemanticMetadata
and slide construction. It does three things, all rule-based (no LLM):

  1. extract_findings()  — score & rank every notable thing in the data.
  2. select_archetype()  — decide WHICH story this dataset tells.
  3. plan_slides()       — emit a varied, paced, prioritized slide blueprint list.

The builder (presentation_builder.py) turns the blueprints into slide dicts and
reuses the existing compute_* helpers. The LLM only writes prose afterwards.

Design principle: the planner never formats numbers or invents structure beyond
what the data supports. It ranks and selects; the builder presents.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from semantic_parser.models import SemanticMetadata
from schema_assembler.cognition import CognitionProfile, get_profile
from schema_assembler.data_computer import compute_kpi_data
from analyst_voice import Change as _Change, headline as _voice_headline, sentence as _voice_sentence

# ── Severity mapping (shared shape with builder's insight severities) ───────────
_SIGNAL_SEVERITY: dict[str, str] = {
    "growth_leader":    "positive",
    "top_performer":    "positive",
    "decline_risk":     "negative",
    "bottom_performer": "negative",
    "outlier_high":     "warning",
    "outlier_low":      "warning",
    "anomaly":          "warning",
    "correlation":      "info",
    "seasonal_peak":    "info",
}

# Score above which the #1 finding earns a dedicated full-screen stat slide.
STAT_SCORE_THRESHOLD = 40.0

# Charts whose matched finding sits in the top-N get hero emphasis.
_HERO_FINDING_DEPTH = 3

# Kinds that can headline the deck (lead the story / fill the climax stat).
# Seasonality/correlation/forecast are supporting context, never the headline number.
_HEADLINE_KINDS = frozenset({"signal", "kpi_move"})

# Score multipliers — keep contextual findings from usurping the business headline.
_KIND_WEIGHT: dict[str, float] = {
    "signal":      1.0,
    "kpi_move":    1.0,
    "forecast":    0.55,
    "correlation": 0.6,
    "seasonality": 0.5,
}


# ── Stage 1: Findings ───────────────────────────────────────────────────────────

@dataclass
class Finding:
    """One scored, rankable thing the data says."""
    kind: str                       # signal | kpi_move | forecast | correlation | seasonality
    column: str
    title: str                      # short headline, e.g. "Diesel revenue up 31%"
    detail: str                     # one-line description
    severity: str                   # positive | negative | warning | info
    score: float                    # 0–100 composite importance
    magnitude_pct: float | None = None
    value_raw: float | None = None  # raw numeric (kpi_move) — builder formats it
    signal_type: str | None = None
    source: Any = None


_MAG_RE = re.compile(r"([+\-]?\d+(?:\.\d+)?)\s*([%×x])")


def _parse_magnitude(text: str | None) -> float | None:
    """Parse a NarrativeSignal.magnitude string into a signed percent.

    "+31%" -> 31.0, "-18%" -> -18.0, "2.4×" -> 140.0 (a 2.4x multiple = +140%).
    """
    if not text:
        return None
    m = _MAG_RE.search(text)
    if not m:
        return None
    num = float(m.group(1))
    unit = m.group(2)
    if unit in ("×", "x"):
        return (num - 1.0) * 100.0
    return num


def _score(
    magnitude_pct: float | None,
    confidence: float = 0.6,
    kpi_rank: int = 0,
    variance: float = 0.0,
) -> float:
    """Composite importance score in 0–100. Magnitude dominates; the rest break ties."""
    mag = min(abs(magnitude_pct or 0.0), 100.0)
    rank_bonus = {1: 100.0, 2: 70.0, 3: 50.0}.get(kpi_rank, 20.0 if kpi_rank > 3 else 0.0)
    var = min(max(variance, 0.0), 1.0) * 100.0
    return round(
        0.50 * mag
        + 0.25 * (confidence * 100.0)
        + 0.15 * rank_bonus
        + 0.10 * var,
        2,
    )


def extract_findings(df: pd.DataFrame, metadata: SemanticMetadata) -> list[Finding]:
    """Pull every notable finding from the metadata, scored and ranked desc.

    Deduplicated by column (best score wins) so one column can't dominate the
    whole narrative. KPI-grid ordering is handled separately by score_for_column().
    """
    measure_by_col = {m.column: m for m in metadata.measures}
    findings: list[Finding] = []

    # ── Narrative signals (richest story material) ──
    for sig in metadata.narrative_signals:
        stype = sig.signal_type.value
        sev = _SIGNAL_SEVERITY.get(stype, "info")
        pct = _parse_magnitude(sig.magnitude)
        m = measure_by_col.get(sig.column)
        col_title = (m.suggested_title if m else sig.column.replace("_", " ").title())
        mag_txt = f" ({sig.magnitude})" if sig.magnitude else ""
        findings.append(Finding(
            kind="signal",
            column=sig.column,
            title=f"{col_title}{mag_txt}",
            detail=sig.description,
            severity=sev,
            score=_score(
                pct,
                confidence=0.85,
                kpi_rank=(m.kpi_rank if m else 0),
                variance=(m.variance_score if m else 0.0),
            ),
            magnitude_pct=pct,
            signal_type=stype,
            source=sig,
        ))

    # ── KPI moves (second-half vs first-half deltas) ──
    kpi_measures = [m for m in metadata.measures if m.is_kpi_candidate] or metadata.measures
    for m in kpi_measures[:6]:
        computed = compute_kpi_data(df, m, metadata)
        if computed.changePercent is None:
            continue
        pct = computed.changePercent
        sev = "positive" if pct > 1 else ("negative" if pct < -1 else "info")
        # Analyst voice: a grounded human sentence instead of "moved +X% across the analysed
        # period." The canonical number is passed in and survives verbatim (fact gate holds).
        _chg = _Change(metric=m.suggested_title, pct=pct, severity=sev, timeframe="over the period")
        findings.append(Finding(
            kind="kpi_move",
            column=m.column,
            title=_voice_headline(_chg),
            detail=_voice_sentence(_chg),
            severity=sev,
            score=_score(pct, confidence=m.confidence, kpi_rank=m.kpi_rank, variance=m.variance_score),
            magnitude_pct=pct,
            value_raw=computed.value,
            source=m,
        ))

    # ── Forecast opportunity ──
    if metadata.forecast_candidates and metadata.time_series and metadata.time_series.is_forecast_ready:
        fc = metadata.forecast_candidates[0]
        m = measure_by_col.get(fc.column)
        col_title = (m.suggested_title if m else fc.column.replace("_", " ").title())
        findings.append(Finding(
            kind="forecast",
            column=fc.column,
            title=f"{col_title} is forecastable",
            detail=f"{col_title} has a clean enough signal to project {fc.suggested_horizon} periods ahead.",
            severity="info",
            score=_score(None, confidence=fc.confidence, kpi_rank=(m.kpi_rank if m else 0)),
            source=fc,
        ))

    # ── Strong correlations ──
    for c in metadata.correlations:
        if c.strength != "strong":
            continue
        a = c.column_a.replace("_", " ").title()
        b = c.column_b.replace("_", " ").title()
        findings.append(Finding(
            kind="correlation",
            column=c.column_a,
            title=f"{a} tracks {b}",
            detail=f"{a} and {b} move together (r={c.pearson_r:.2f}) — a lever worth exploiting.",
            severity="info",
            score=_score(abs(c.pearson_r) * 100.0, confidence=0.7),
            magnitude_pct=abs(c.pearson_r) * 100.0,
            signal_type="correlation",
            source=c,
        ))
        break  # one correlation finding is enough

    # ── Seasonality ──
    ts = metadata.time_series
    if ts and ts.seasonal and (ts.seasonality_strength or 0) >= 0.5:
        findings.append(Finding(
            kind="seasonality",
            column=ts.date_column,
            title="Clear seasonal pattern",
            detail=f"Demand follows a repeating seasonal cycle (strength {ts.seasonality_strength:.0%}).",
            severity="info",
            score=_score((ts.seasonality_strength or 0) * 100.0, confidence=0.75),
            magnitude_pct=(ts.seasonality_strength or 0) * 100.0,
            signal_type="seasonal_peak",
            source=ts,
        ))

    # Dampen contextual (non-headline) findings so they support rather than lead.
    for f in findings:
        f.score = round(f.score * _KIND_WEIGHT.get(f.kind, 1.0), 2)

    # Dedupe by column — keep the highest-scoring finding per column
    best_by_col: dict[str, Finding] = {}
    for f in findings:
        cur = best_by_col.get(f.column)
        if cur is None or f.score > cur.score:
            best_by_col[f.column] = f

    ranked = sorted(best_by_col.values(), key=lambda f: f.score, reverse=True)

    # Now that the order is known, give the #1 KPI move its grounded standout ("the clearest
    # tailwind in the set" / "the sharpest move"). Only the true rank-0 finding earns it, so the
    # qualifier never repeats across cards. The `source` measure carries the display name.
    if ranked and ranked[0].kind == "kpi_move" and ranked[0].magnitude_pct is not None:
        top = ranked[0]
        metric = getattr(top.source, "suggested_title", None)
        if metric:
            chg = _Change(metric=metric, pct=top.magnitude_pct, rank=0,
                          severity=top.severity, timeframe="over the period")
            top.title = _voice_headline(chg)
            top.detail = _voice_sentence(chg)
    return ranked


def score_for_column(findings: list[Finding], column: str) -> float:
    """Importance score for a column (used to order the KPI grid). 0 if none."""
    for f in findings:
        if f.column == column:
            return f.score
    return 0.0


# ── Stage 2: Archetype ──────────────────────────────────────────────────────────

@dataclass
class Archetype:
    id: str
    hero_kicker: str            # subtitle tone, e.g. "Growth Story"
    narrative_title: str        # title for the narrative slide
    frame: str                  # one-clause framing prefix for narrative prose
    accent_shift: str | None    # optional hex accent nudge (design intent); None = theme default
    template: list[str]         # ordered beat keys (interleaved data/narrative)


# Beat templates are pre-interleaved so the pacing rule (no two same-type in a
# row) holds naturally once unavailable beats are filtered out.
_ARCHETYPES: dict[str, Archetype] = {
    "growth_story": Archetype(
        id="growth_story",
        hero_kicker="Growth Story",
        narrative_title="The Growth Story",
        frame="Momentum is the headline",
        accent_shift=None,
        template=["hero", "narrative", "stat", "kpi", "chart0", "forecast", "chart1", "insight", "recommendation", "summary"],
    ),
    "risk_alert": Archetype(
        id="risk_alert",
        hero_kicker="Risk Briefing",
        narrative_title="What Needs Attention",
        frame="A risk is emerging",
        accent_shift="#ef4444",
        template=["hero", "narrative", "stat", "insight", "kpi", "chart0", "recommendation", "chart1", "forecast", "summary"],
    ),
    "turnaround": Archetype(
        id="turnaround",
        hero_kicker="Turnaround Analysis",
        narrative_title="A Mixed Picture",
        frame="The story cuts both ways",
        accent_shift=None,
        template=["hero", "narrative", "kpi", "stat", "chart0", "insight", "chart1", "forecast", "recommendation", "summary"],
    ),
    "opportunity": Archetype(
        id="opportunity",
        hero_kicker="Opportunity Scan",
        narrative_title="Where the Upside Is",
        frame="An opening is visible in the data",
        accent_shift=None,
        template=["hero", "narrative", "stat", "chart0", "kpi", "insight", "chart1", "forecast", "recommendation", "summary"],
    ),
    "steady_state": Archetype(
        id="steady_state",
        hero_kicker="Performance Review",
        narrative_title="Holding Steady",
        frame="Performance is stable",
        accent_shift=None,
        template=["hero", "narrative", "kpi", "chart0", "forecast", "chart1", "insight", "recommendation", "summary"],
    ),
}


def select_archetype(findings: list[Finding], metadata: SemanticMetadata) -> Archetype:
    """Pick the story archetype, GUARDED by importance-weighted polarity (Phase 22 slice 7).

    The polarity verdict is authoritative for framing direction: a positive-dominant set can
    never be a risk_alert, and a negative-dominant set can never be a growth_story — no matter
    how a single high-magnitude outlier scores. Within the guard, opportunity vs growth and
    the steady-state floor are refined as before.

    Phase 33.6: z-score calibration applied post-selection.  A risk_alert or growth_story on a
    flat dataset (z < 1.0) is overridden to steady_state."""
    from narrative_polarity import Polarity, classify_polarity

    if not findings:
        return _ARCHETYPES["steady_state"]

    assessment = classify_polarity(findings)
    max_mag = max((abs(f.magnitude_pct or 0) for f in findings), default=0.0)
    has_opportunity = (
        findings[0].kind == "correlation"
        or any(f.signal_type in ("outlier_high", "correlation") for f in findings[:3])
    )

    # No material movement → steady state regardless of which way the tiny signals lean.
    if assessment.polarity is Polarity.NEUTRAL or max_mag < 8:
        return _ARCHETYPES["steady_state"]
    if assessment.polarity is Polarity.MIXED:
        candidate = _ARCHETYPES["turnaround"]
    elif assessment.polarity is Polarity.NEGATIVE:
        candidate = _ARCHETYPES["risk_alert"]
    elif has_opportunity:
        candidate = _ARCHETYPES["opportunity"]
    else:
        candidate = _ARCHETYPES["growth_story"]

    # Phase 33.6: z-score calibration — prevent alarming decks on flat datasets
    calibrated_id = _calibrate_archetype_id(candidate.id, findings, metadata)
    return _ARCHETYPES.get(calibrated_id, candidate)


def _calibrate_archetype_id(
    proposed_id: str, findings: list[Finding], metadata: SemanticMetadata
) -> str:
    """Apply z-score calibration to the proposed archetype id. Fails safe (returns proposed_id)."""
    try:
        from trust_layer.archetype_validator import calibrate_archetype
        # Use the lead finding's magnitude as the signal
        lead_mag = findings[0].magnitude_pct if findings else None
        # Collect all magnitudes as a proxy for historical volatility
        mags = [f.magnitude_pct for f in findings if f.magnitude_pct is not None]
        if len(mags) < 2:
            return proposed_id  # insufficient data — trust polarity gate
        # Treat the spread of magnitudes across findings as a volatility proxy
        historical_deltas = mags[1:]  # everything except the lead signal
        cal = calibrate_archetype(
            proposed_archetype=proposed_id,
            delta_pct=lead_mag,
            historical_deltas=historical_deltas,
        )
        return cal.calibrated_archetype
    except Exception:
        return proposed_id


def resolve_archetype(
    override: str | None, findings: list[Finding], metadata: SemanticMetadata
) -> Archetype:
    """Use a caller-supplied archetype id when it's valid (Communication Studio intent),
    otherwise fall back to data-driven selection. Keeps the planner deterministic."""
    if override and override in _ARCHETYPES:
        return _ARCHETYPES[override]
    return select_archetype(findings, metadata)


# ── Stage 3: Slide planning ──────────────────────────────────────────────────────

@dataclass
class SlideBlueprint:
    slide_type: str                 # hero | narrative | stat | kpi | chart | forecast | insight | recommendation | summary
    layout: str = "default"         # grid | spotlight | full | split | default
    emphasis: str = "normal"        # hero | normal | aside
    findings: list[Finding] = field(default_factory=list)
    viz: Any = None                 # VizRecommendation for chart beats
    beat: str = ""                  # original beat key (for debugging / ids)


def _select_charts(findings: list[Finding], metadata: SemanticMetadata, max_charts: int) -> list[tuple[Any, Finding | None]]:
    """Order viz recommendations to SUPPORT the top findings.

    Prefer a viz whose y_column matches an as-yet-unused top finding; then fall
    back to remaining viz by priority. Returns (viz, matched_finding|None) pairs.
    """
    vizzes = list(metadata.viz_recommendations)
    used_viz: set[int] = set()
    pairs: list[tuple[Any, Finding | None]] = []

    # First pass: match findings (in rank order) to a viz on the same column
    for f in findings:
        if len(pairs) >= max_charts:
            break
        for i, v in enumerate(vizzes):
            if i in used_viz:
                continue
            if v.y_column == f.column or v.x_column == f.column or v.group_by == f.column:
                pairs.append((v, f))
                used_viz.add(i)
                break

    # Second pass: fill remaining slots with highest-priority unused viz
    for i, v in sorted(enumerate(vizzes), key=lambda iv: iv[1].priority):
        if len(pairs) >= max_charts:
            break
        if i in used_viz:
            continue
        pairs.append((v, None))
        used_viz.add(i)

    return pairs[:max_charts]


def plan_slides(
    archetype: Archetype,
    findings: list[Finding],
    metadata: SemanticMetadata,
    profile: CognitionProfile | str,
    has_forecast: bool,
) -> list[SlideBlueprint]:
    """Turn an archetype + ranked findings into an ordered, paced slide plan.

    The CognitionProfile decides which beats survive (narrative depth), how many
    chart slides are allowed (visual density), and the pacing of the deck.
    """
    if not isinstance(profile, CognitionProfile):
        profile = get_profile(profile)
    allowed = profile.beats
    template_charts = sum(1 for b in archetype.template if b.startswith("chart") and b in allowed)
    max_charts = min(template_charts, profile.chart_slide_cap)
    chart_pairs = _select_charts(findings, metadata, max_charts)
    num_charts = len(chart_pairs)

    # The climax stat must be a concrete business metric, not a context finding.
    lead = next((f for f in findings if f.kind in _HEADLINE_KINDS), None)
    stat_available = lead is not None and lead.score >= STAT_SCORE_THRESHOLD
    has_signals = bool(metadata.narrative_signals)

    # Decide which beats survive availability filters, preserving template order.
    ordered_beats: list[str] = []
    for beat in archetype.template:
        if beat not in allowed:
            continue
        if beat == "stat" and not stat_available:
            continue
        if beat == "forecast" and not has_forecast:
            continue
        if beat == "insight" and not has_signals:
            continue
        if beat.startswith("chart"):
            idx = int(beat[-1])
            if idx >= num_charts:
                continue
        ordered_beats.append(beat)

    # The first chart that supports a top finding gets hero emphasis + full layout.
    hero_chart_beat: str | None = None
    for beat in ordered_beats:
        if beat.startswith("chart"):
            idx = int(beat[-1])
            _, matched = chart_pairs[idx]
            if matched is not None and matched in findings[:_HERO_FINDING_DEPTH]:
                hero_chart_beat = beat
                break

    # Phase 46F — a slide is not a dashboard: the KPI slide must have one focal point, never an
    # equal grid of widgets. It always leads with the top-ranked KPI (spotlight) and demotes the
    # rest to a supporting row. (The frontend renders spotlight only when >1 KPI; a lone KPI is
    # unaffected.) This replaces the old grid fallback that read like exported dashboard cards.
    kpi_layout = "spotlight"

    blueprints: list[SlideBlueprint] = []
    for beat in ordered_beats:
        if beat == "hero":
            blueprints.append(SlideBlueprint("hero", "default", "hero", findings[:1], beat=beat))
        elif beat == "narrative":
            blueprints.append(SlideBlueprint("narrative", "default", "normal", findings[:3], beat=beat))
        elif beat == "stat":
            stat_findings = [lead] if lead is not None else findings[:1]
            blueprints.append(SlideBlueprint("stat", "spotlight", "hero", stat_findings, beat=beat))
        elif beat == "kpi":
            blueprints.append(SlideBlueprint("kpi", kpi_layout, "normal", findings, beat=beat))
        elif beat.startswith("chart"):
            idx = int(beat[-1])
            viz, matched = chart_pairs[idx]
            is_hero = beat == hero_chart_beat
            blueprints.append(SlideBlueprint(
                "chart",
                "full" if is_hero else "split",
                "hero" if is_hero else "normal",
                [matched] if matched else [],
                viz=viz,
                beat=beat,
            ))
        elif beat == "forecast":
            blueprints.append(SlideBlueprint("forecast", "default", "normal", beat=beat))
        elif beat == "insight":
            blueprints.append(SlideBlueprint("insight", "default", "normal", findings, beat=beat))
        elif beat == "recommendation":
            blueprints.append(SlideBlueprint("recommendation", "default", "normal", findings, beat=beat))
        elif beat == "summary":
            blueprints.append(SlideBlueprint("summary", "default", "normal", findings, beat=beat))

    return _enforce_pacing(blueprints)


def _enforce_pacing(blueprints: list[SlideBlueprint]) -> list[SlideBlueprint]:
    """Pacing rule: never show two same-type slides back to back.

    Templates are pre-interleaved, but availability filtering (e.g. a missing
    forecast between two charts) can collapse same-type beats together. This
    greedy pass reorders the middle while pinning the opening hero and closing
    summary so the deck's bookends never move.
    """
    if len(blueprints) < 3:
        return blueprints

    head = blueprints[:1] if blueprints[0].slide_type == "hero" else []
    tail = blueprints[-1:] if blueprints[-1].slide_type == "summary" else []
    middle = blueprints[len(head): len(blueprints) - len(tail)]

    result: list[SlideBlueprint] = list(head)
    pending = list(middle)
    while pending:
        nxt = pending.pop(0)
        prev_type = result[-1].slide_type if result else None
        if nxt.slide_type == prev_type:
            swap_idx = next(
                (j for j, b in enumerate(pending) if b.slide_type != nxt.slide_type),
                None,
            )
            if swap_idx is not None:
                result.append(pending.pop(swap_idx))
                pending.insert(0, nxt)
                continue
        result.append(nxt)
    result.extend(tail)
    return result
