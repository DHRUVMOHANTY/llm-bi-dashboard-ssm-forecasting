"""Visual Intent Layer: deterministic per-slide visual cognition."""
from schema_assembler.narrative_planner import Finding, SlideBlueprint, _ARCHETYPES
from schema_assembler.visual_intelligence import compute_visual_intent


def _bp(slide_type, layout="default", emphasis="normal", findings=None):
    return SlideBlueprint(slide_type, layout, emphasis, findings or [], beat=slide_type)


def _finding(severity, score):
    return Finding(
        kind="signal", column="revenue", title="t", detail="d",
        severity=severity, score=score, magnitude_pct=score,
    )


GROWTH = _ARCHETYPES["growth_story"]


def test_stat_is_the_climax_and_most_cinematic():
    vi = compute_visual_intent(_bp("stat", "spotlight", "hero"), GROWTH, "spacious", 2, 6)
    assert vi["pacingRole"] == "climax"
    assert vi["layoutStyle"] == "cinematic"
    assert vi["cinematicLevel"] >= 0.9
    assert vi["hierarchy"] == "hero"


def test_hero_opens_and_summary_closes():
    opener = compute_visual_intent(_bp("hero", emphasis="hero"), GROWTH, "spacious", 0, 5)
    closer = compute_visual_intent(_bp("summary"), GROWTH, "spacious", 4, 5)
    assert opener["pacingRole"] == "open"
    assert closer["pacingRole"] == "close"


def test_narrative_is_a_breather_and_low_cinematic():
    vi = compute_visual_intent(_bp("narrative"), GROWTH, "standard", 1, 5)
    assert vi["pacingRole"] == "breather"
    assert vi["cinematicLevel"] < 0.5


def test_visual_weight_tracks_finding_score():
    weak = compute_visual_intent(_bp("kpi", "grid", findings=[_finding("positive", 10)]), GROWTH, "standard", 2, 6)
    strong = compute_visual_intent(_bp("kpi", "grid", findings=[_finding("positive", 95)]), GROWTH, "standard", 2, 6)
    assert strong["visualWeight"] > weak["visualWeight"]


def test_mood_from_finding_severity_overrides_archetype():
    # A negative finding inside a growth deck still reads as urgent on that slide.
    vi = compute_visual_intent(_bp("stat", findings=[_finding("negative", 40)]), GROWTH, "standard", 2, 6)
    assert vi["mood"] == "urgent"


def test_mood_falls_back_to_archetype_when_no_findings():
    vi = compute_visual_intent(_bp("hero"), _ARCHETYPES["risk_alert"], "standard", 0, 5)
    assert vi["mood"] == "urgent"
    vi2 = compute_visual_intent(_bp("hero"), GROWTH, "standard", 0, 5)
    assert vi2["mood"] == "optimistic"


def test_full_chart_more_cinematic_than_split():
    full = compute_visual_intent(_bp("chart", "full"), GROWTH, "standard", 3, 7)
    split = compute_visual_intent(_bp("chart", "split"), GROWTH, "standard", 3, 7)
    assert full["cinematicLevel"] > split["cinematicLevel"]
    assert full["attentionFlow"] == "chart_dominant"
    assert split["attentionFlow"] == "chart_to_text"


def test_all_keys_present_and_bounded():
    vi = compute_visual_intent(_bp("kpi", "grid"), GROWTH, "compact", 1, 4)
    for k in ("visualWeight", "mood", "hierarchy", "density", "pacingRole",
              "layoutStyle", "attentionFlow", "cinematicLevel"):
        assert k in vi
    assert 0.0 <= vi["visualWeight"] <= 1.0
    assert 0.0 <= vi["cinematicLevel"] <= 1.0
    assert vi["density"] == "compact"
