"""Cognition profiles: the single source of truth for detail levels."""
from schema_assembler.cognition import get_profile, scale_tokens


def test_three_levels_resolve():
    assert get_profile("minimal").level == "minimal"
    assert get_profile("medium").level == "medium"
    assert get_profile("detailed").level == "detailed"


def test_unknown_level_defaults_to_medium():
    assert get_profile(None).level == "medium"
    assert get_profile("banana").level == "medium"


def test_density_increases_with_detail():
    mn, md, dt = get_profile("minimal"), get_profile("medium"), get_profile("detailed")
    # counts strictly increase with detail level
    assert mn.kpi_count < md.kpi_count < dt.kpi_count
    assert mn.chart_count < md.chart_count <= dt.chart_count
    assert mn.insight_count < md.insight_count < dt.insight_count


def test_chart_complexity_widens_with_detail():
    mn, md, dt = get_profile("minimal"), get_profile("medium"), get_profile("detailed")
    # allowed chart types are a widening set
    assert mn.allowed_chart_types <= md.allowed_chart_types <= dt.allowed_chart_types
    assert "stacked_bar" in dt.allowed_chart_types
    assert "stacked_bar" not in mn.allowed_chart_types


def test_minimal_is_spacious_detailed_is_compact():
    assert get_profile("minimal").density == "spacious"
    assert get_profile("detailed").density == "compact"
    assert get_profile("minimal").grid_row_height > get_profile("detailed").grid_row_height


def test_forecast_detail_scales():
    assert get_profile("minimal").forecast_confidence_interval is False
    assert get_profile("medium").forecast_confidence_interval is True
    assert get_profile("detailed").forecast_anomaly_detection is True


def test_table_only_from_medium():
    assert get_profile("minimal").include_table is False
    assert get_profile("medium").include_table is True


def test_contextual_analysis_only_detailed():
    assert get_profile("minimal").include_contextual_analysis is False
    assert get_profile("detailed").include_contextual_analysis is True


def test_scale_tokens_monotonic_and_floored():
    base = 50
    assert scale_tokens(base, get_profile("minimal")) < base          # 0.7x
    assert scale_tokens(base, get_profile("detailed")) > base          # 1.4x
    assert scale_tokens(1, get_profile("minimal")) >= 8                # floor
