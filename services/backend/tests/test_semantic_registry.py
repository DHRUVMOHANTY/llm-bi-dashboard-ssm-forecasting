"""
Semantic Metric Registry tests (Analytics Quality Sprint 1).

Directly proves the mission's headline bug is fixed: a RATIO value (a stored fraction) scales
UP ×100 for display; a PERCENTAGE value (already stored in percentage points) does NOT get
scaled again — the exact reverse of the pre-existing ``query_dashboard.builder`` condition
that produced Attrition Rate = 1154% / Retention Rate = 8869% / Absenteeism = 447%.
"""
from __future__ import annotations

from semantic_registry import (
    SemanticType,
    ValidationState,
    build_semantic_registry,
    check_format_mismatch,
    check_range,
    check_unit_mismatch,
    classify_semantic_type,
    render_display_value,
    render_metric,
    render_rule_for,
    semantic_integrity_score,
)
from semantic_registry.models import SemanticClassification, SemanticMetricEntry
from semantic_registry.validation import expected_range_for


# ── Step 1/2: classification ────────────────────────────────────────────────────────────

def test_classification_never_leaves_a_metric_untyped():
    c = classify_semantic_type("Totally Unrecognizable Column Xyz")
    assert c.semantic_type == SemanticType.UNKNOWN
    assert c.source == "default"


def test_classification_from_format_hint_percent():
    c = classify_semantic_type("Employee Attrition Rate", format_hint="percent")
    assert c.semantic_type == SemanticType.PERCENTAGE


def test_classification_from_format_hint_ratio():
    c = classify_semantic_type("Conversion Ratio", format_hint="ratio")
    assert c.semantic_type == SemanticType.RATIO


def test_classification_index_by_name():
    c = classify_semantic_type("Productivity Index")
    assert c.semantic_type == SemanticType.INDEX


def test_classification_duration_by_name():
    c = classify_semantic_type("Time To Hire")
    assert c.semantic_type == SemanticType.DURATION


def test_classification_score_by_name():
    c = classify_semantic_type("Customer Satisfaction Score")
    assert c.semantic_type == SemanticType.SCORE


def test_classification_currency_by_name():
    c = classify_semantic_type("Payroll Cost")
    assert c.semantic_type == SemanticType.CURRENCY


# ── Step 3: THE bug fix — rendering / scaling ───────────────────────────────────────────

def test_ratio_is_scaled_up_for_display():
    """A genuine fraction (0.6 = 60%) must be multiplied by 100 for display."""
    rule = render_rule_for(SemanticType.RATIO)
    assert render_display_value(0.6, rule) == 60.0
    assert rule.legacy_format == "percent"


def test_percentage_is_not_scaled_again():
    """The mission's exact bug: 11.54 (already 11.54%) must NOT become 1154."""
    rule = render_rule_for(SemanticType.PERCENTAGE)
    assert render_display_value(11.54, rule) == 11.54


def test_retention_8869_reproduces_as_impossible_before_being_caught():
    """If a value SOMEHOW still arrives already-double-scaled (e.g. stale upstream data),
    the registry's own range check must catch it as impossible, not silently accept it."""
    entry = SemanticMetricEntry(
        name="Retention Rate",
        classification=SemanticClassification("Retention Rate", SemanticType.PERCENTAGE, 0.9, "test"),
        render_rule=render_rule_for(SemanticType.PERCENTAGE),
        validation_range=expected_range_for("Retention Rate", SemanticType.PERCENTAGE))
    rendered = render_metric(entry, 8869.0)
    assert rendered.validation_state == ValidationState.WARNING
    assert rendered.warning is not None
    assert rendered.warning.code == "impossible_range"
    assert "impossible percentage" in rendered.warning.message.lower()


def test_the_exact_mission_examples_render_correctly():
    """Employee Attrition 23.4%, Payroll Cost currency, Productivity Index 81.2 — Step 6's
    own worked examples, end to end through classify -> rule -> render."""
    attrition = classify_semantic_type("Employee Attrition Rate", format_hint="percent")
    rule = render_rule_for(attrition.semantic_type)
    assert round(render_display_value(23.4, rule), 1) == 23.4  # not 2340.0

    payroll = classify_semantic_type("Payroll Cost", format_hint="currency")
    assert payroll.semantic_type == SemanticType.CURRENCY

    idx = classify_semantic_type("Productivity Index")
    idx_rule = render_rule_for(idx.semantic_type)
    assert idx_rule.legacy_format == "number"   # never "percent" for an index
    assert round(render_display_value(81.2, idx_rule), 1) == 81.2


# ── Step 5: semantic warnings ────────────────────────────────────────────────────────────

def test_impossible_percentage_warning():
    w = check_range("Retention Rate", SemanticType.PERCENTAGE, 8869.0,
                    expected_range_for("Retention Rate", SemanticType.PERCENTAGE))
    assert w is not None
    assert w.code == "impossible_range"
    assert "impossible percentage" in w.message.lower()


def test_incorrect_unit_warning_for_currency_named_percentage():
    w = check_unit_mismatch("Payroll Cost", SemanticType.PERCENTAGE)
    assert w is not None
    assert w.code == "incorrect_unit"


def test_no_incorrect_unit_warning_for_a_real_percentage():
    w = check_unit_mismatch("Employee Attrition Rate", SemanticType.PERCENTAGE)
    assert w is None


def test_index_should_not_use_percent_formatting():
    w = check_format_mismatch("Productivity Index", SemanticType.INDEX, "percent")
    assert w is not None
    assert w.code == "format_mismatch"
    assert "should not use percentage formatting" in w.message.lower()


def test_warnings_never_raise_on_pathological_input():
    """Warnings must never crash generation (mission's own Step 5 requirement)."""
    w1 = check_range("", SemanticType.UNKNOWN, float("nan"),
                     expected_range_for("", SemanticType.UNKNOWN))
    w2 = check_unit_mismatch("", SemanticType.UNKNOWN)
    w3 = check_format_mismatch("", SemanticType.UNKNOWN, "number")
    # nan comparisons are always False, so no range warning fires; nothing raises either way.
    assert w1 is None or isinstance(w1.message, str)
    assert w2 is None
    assert w3 is None


def test_roi_and_contribution_may_exceed_100_percent():
    """Step 4's explicit carve-out: ROI/Contribution-style metrics are not flagged just for
    exceeding 100%."""
    rng = expected_range_for("ROI", SemanticType.PERCENTAGE)
    w = check_range("ROI", SemanticType.PERCENTAGE, 340.0, rng)
    assert w is None


# ── Step 7: integrity score ──────────────────────────────────────────────────────────────

def test_integrity_score_is_perfect_when_nothing_is_wrong():
    c = SemanticClassification("Employee Attrition Rate", SemanticType.PERCENTAGE, 0.9, "test")
    b = semantic_integrity_score(c, None)
    assert b.score == 100.0
    assert b.correct_unit and b.correct_type and b.valid_range and b.correct_formatting


def test_integrity_score_drops_for_unknown_type():
    c = SemanticClassification("Mystery Column", SemanticType.UNKNOWN, 0.2, "default")
    b = semantic_integrity_score(c, None)
    assert b.score == 75.0   # 3 of 4 factors still pass; only correct_type fails
    assert not b.correct_type


def test_integrity_score_drops_for_impossible_range_warning():
    from semantic_registry.models import SemanticWarning
    c = SemanticClassification("Retention Rate", SemanticType.PERCENTAGE, 0.9, "test")
    w = SemanticWarning(metric="Retention Rate", code="impossible_range", message="x")
    b = semantic_integrity_score(c, w)
    assert b.score == 75.0
    assert not b.valid_range


# ── Step 1: full registry build (integration, against a real semantic model) ────────────

def test_build_registry_from_real_model(tmp_path):
    from sqlalchemy import create_engine, text

    from data_connectors import ConnectionConfig, SourceKind
    from runtime_query_engine import default_engine

    db = tmp_path / "semreg.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE hr (id INTEGER PRIMARY KEY, month DATE, "
                       "attrition_rate REAL, payroll_cost REAL, headcount INTEGER)"))
        for m in range(1, 9):
            c.execute(text("INSERT INTO hr VALUES (:i, :d, :a, :p, :h)"),
                     {"i": m, "d": f"2024-{m:02d}-01", "a": 11.5 + m, "p": 50000.0 * m, "h": 200 + m})
    eng.dispose()
    cfg = ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="SemReg")
    bundle = default_engine.get_bundle(cfg)

    registry = build_semantic_registry(bundle.model, bundle.catalog)
    assert len(registry.entries) > 0
    for entry in registry.entries.values():
        assert entry.classification.semantic_type is not None
        assert entry.render_rule.legacy_format in ("currency", "percent", "number", "compact")
