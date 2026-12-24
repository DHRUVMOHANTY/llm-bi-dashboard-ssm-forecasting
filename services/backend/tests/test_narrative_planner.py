"""Narrative planning brain: archetype rules, pacing, climax, ranking."""
from schema_assembler.cognition import get_profile
from schema_assembler.narrative_planner import (
    Finding,
    SlideBlueprint,
    _HEADLINE_KINDS,
    STAT_SCORE_THRESHOLD,
    _enforce_pacing,
    extract_findings,
    plan_slides,
    score_for_column,
    select_archetype,
)


def _f(severity, mag, *, kind="signal", column="revenue", score=None, signal_type=None):
    return Finding(
        kind=kind, column=column, title=f"{column} {mag}", detail="d",
        severity=severity, score=score if score is not None else abs(mag),
        magnitude_pct=mag, signal_type=signal_type,
    )


# ── Archetype selection rules ────────────────────────────────────────────────────

def test_archetype_empty_is_steady_state():
    assert select_archetype([], None).id == "steady_state"


def test_archetype_growth_story():
    a = select_archetype([_f("positive", 30, score=80)], None)
    assert a.id == "growth_story"


def test_archetype_risk_alert():
    a = select_archetype([_f("negative", -25, score=70)], None)
    assert a.id == "risk_alert"


def test_archetype_turnaround_needs_both_strong_signs():
    findings = [_f("positive", 30, score=80, column="revenue"),
                _f("negative", -20, score=75, column="cost")]
    assert select_archetype(findings, None).id == "turnaround"


def test_archetype_steady_when_all_magnitudes_small():
    findings = [_f("info", 3, score=10), _f("info", 2, score=8, column="units_sold")]
    assert select_archetype(findings, None).id == "steady_state"


# ── Pacing: no two consecutive same-type slides ──────────────────────────────────

def test_enforce_pacing_separates_adjacent_duplicates():
    bps = [
        SlideBlueprint("hero"),
        SlideBlueprint("chart"), SlideBlueprint("chart"),
        SlideBlueprint("insight"),
        SlideBlueprint("summary"),
    ]
    out = [b.slide_type for b in _enforce_pacing(bps)]
    assert out[0] == "hero" and out[-1] == "summary"      # bookends pinned
    assert all(a != b for a, b in zip(out, out[1:]))      # no adjacent dups


def test_enforce_pacing_keeps_short_lists_untouched():
    bps = [SlideBlueprint("hero"), SlideBlueprint("kpi")]
    assert [b.slide_type for b in _enforce_pacing(bps)] == ["hero", "kpi"]


def test_plan_slides_pacing(panel_df, meta):
    findings = extract_findings(panel_df, meta)
    arch = select_archetype(findings, meta)
    has_forecast = bool(
        meta.forecast_candidates and meta.time_series and meta.time_series.is_forecast_ready
    )
    bps = plan_slides(arch, findings, meta, get_profile("detailed"), has_forecast)
    types = [b.slide_type for b in bps]
    assert types[0] == "hero"
    assert all(a != b for a, b in zip(types, types[1:])), types


# ── Climax stat selection ────────────────────────────────────────────────────────

def test_stat_climax_uses_headline_finding(panel_df, meta):
    findings = extract_findings(panel_df, meta)
    arch = select_archetype(findings, meta)
    bps = plan_slides(arch, findings, meta, get_profile("detailed"), has_forecast=False)
    types = [b.slide_type for b in bps]
    lead = next((f for f in findings if f.kind in _HEADLINE_KINDS), None)
    if lead and lead.score >= STAT_SCORE_THRESHOLD:
        assert "stat" in types
        stat = next(b for b in bps if b.slide_type == "stat")
        assert stat.findings and stat.findings[0].kind in _HEADLINE_KINDS


# ── Importance ranking consistency ───────────────────────────────────────────────

def test_findings_sorted_descending_by_score(panel_df, meta):
    findings = extract_findings(panel_df, meta)
    scores = [f.score for f in findings]
    assert scores == sorted(scores, reverse=True)


def test_findings_deduped_by_column(panel_df, meta):
    findings = extract_findings(panel_df, meta)
    cols = [f.column for f in findings]
    assert len(cols) == len(set(cols))


def test_extract_findings_is_deterministic(panel_df, meta):
    a = [(f.column, f.score) for f in extract_findings(panel_df, meta)]
    b = [(f.column, f.score) for f in extract_findings(panel_df, meta)]
    assert a == b


def test_score_for_column_matches_finding(panel_df, meta):
    findings = extract_findings(panel_df, meta)
    top = findings[0]
    assert score_for_column(findings, top.column) == top.score
    assert score_for_column(findings, "no_such_column") == 0.0
