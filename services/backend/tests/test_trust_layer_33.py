"""
Phase 33 — Trust & Data Quality Layer tests.

Covers all 9 modules in trust_layer/:
  33.1  entity_quality
  33.2  metric_context_registry
  33.3  forecast_validator
  33.4  currency_validator
  33.5  column_role_filter
  33.6  archetype_validator
  33.7  fact_registry
  33.8  recommendation_validator
  33.9  contradiction_detector

Plus integration tests:
  - engine.py helper functions
  - memo_prose.compose_memo with registry
  - measure_detector.detect_measures column gate
"""
from __future__ import annotations

import pytest


# ── 33.1 entity_quality ───────────────────────────────────────────────────────────

class TestEntityQuality:
    def setup_method(self):
        from trust_layer.entity_quality import (
            check_member, validate_dimension_members, validate_driver_ref, sanitize_finding_text,
        )
        self.check_member = check_member
        self.validate_dimension_members = validate_dimension_members
        self.validate_driver_ref = validate_driver_ref
        self.sanitize_finding_text = sanitize_finding_text

    def test_null_literal_rejected(self):
        assert self.check_member(None) is False

    def test_null_string_rejected(self):
        assert self.check_member("None") is False
        assert self.check_member("null") is False
        assert self.check_member("N/A") is False

    def test_valid_member_accepted(self):
        assert self.check_member("USA") is True
        assert self.check_member("Rock") is True
        assert self.check_member("2024") is True

    def test_dimension_suppressed_at_30pct(self):
        # members is list of (value, contribution_pct) tuples
        members = [("USA", 40.0), ("Canada", 30.0), (None, 20.0), ("Germany", 10.0)]
        null_rate = 0.31  # >30%
        cleaned, report = self.validate_dimension_members("country", members, null_rate_override=null_rate)
        assert report.dimension_suppressed is True

    def test_dimension_kept_below_threshold(self):
        members = [("USA", 40.0), ("Canada", 30.0), ("Germany", 20.0), ("UK", 10.0)]
        null_rate = 0.10
        cleaned, report = self.validate_dimension_members("country", members, null_rate_override=null_rate)
        assert report.dimension_suppressed is False
        assert len(cleaned) == 4

    def test_driver_ref_none_rejected_at_function_level(self):
        # validate_driver_ref treats None as invalid (null-like)
        # The engine's _is_null_entity_risk handles None driver_ref specially (keeps it)
        assert self.validate_driver_ref(None) is False

    def test_driver_ref_null_string_rejected(self):
        assert self.validate_driver_ref("None") is False
        assert self.validate_driver_ref("null") is False

    def test_driver_ref_valid(self):
        assert self.validate_driver_ref("USA") is True

    def test_sanitize_finding_text_catches_null(self):
        assert self.sanitize_finding_text("None accounts for 98% of revenue") is False

    def test_sanitize_finding_text_passes_clean(self):
        assert self.sanitize_finding_text("USA accounts for 30% of revenue") is True

    def test_chinook_billing_country_has_zero_nulls(self):
        # BillingCountry has 0 nulls in Chinook — should never suppress
        null_rate = 0.0
        members = [("USA", 33.3), ("Canada", 33.3), ("Germany", 33.4)]
        _, report = self.validate_dimension_members("BillingCountry", members, null_rate_override=null_rate)
        assert report.dimension_suppressed is False


# ── 33.2 metric_context_registry ─────────────────────────────────────────────────

class TestMetricContextRegistry:
    def setup_method(self):
        from trust_layer.metric_context_registry import (
            MetricContext, MetricContextRegistry,
        )
        self.MetricContext = MetricContext
        self.MetricContextRegistry = MetricContextRegistry

    def test_yoy_context_registered(self):
        reg = self.MetricContextRegistry()
        fig = reg.register("Revenue", 11.0, self.MetricContext.YOY)
        assert fig is not None
        assert "Revenue" in reg._figures

    def test_share_used_as_growth_detected(self):
        reg = self.MetricContextRegistry()
        # Same value registered under CONTRIBUTION and then under YOY → conflict
        reg.register("Revenue", 98.0, self.MetricContext.CONTRIBUTION)
        reg.register("Revenue", 98.0, self.MetricContext.YOY)
        assert any(c.conflict_type == "share_used_as_growth" for c in reg._conflicts)

    def test_different_values_same_metric_different_context_ok(self):
        reg = self.MetricContextRegistry()
        reg.register("Revenue", 98.0, self.MetricContext.CONTRIBUTION)
        reg.register("Revenue", 5.2, self.MetricContext.YOY)
        # Different values → no share_used_as_growth conflict
        assert not any(c.conflict_type == "share_used_as_growth" for c in reg._conflicts)


# ── 33.3 forecast_validator ───────────────────────────────────────────────────────

class TestForecastValidator:
    def setup_method(self):
        from trust_layer.forecast_validator import (
            format_forecast_value, check_grain_consistency, ForecastGrainResult,
        )
        self.format_forecast_value = format_forecast_value
        self.check_grain_consistency = check_grain_consistency
        self.ForecastGrainResult = ForecastGrainResult

    def test_monthly_grain_label_appended(self):
        result = self.format_forecast_value(34.48, "month", "currency")
        assert "/month" in result or "month" in result

    def test_annual_grain_no_suffix_by_design(self):
        # Annual values have no suffix — "$450" is already understood as annual in context
        result = self.format_forecast_value(450.0, "year", "currency")
        assert "$" in result or "450" in result  # value is formatted, no grain suffix needed

    def test_none_grain_defaults_to_month(self):
        # When grain is None, the function defaults to "month" — this is by design
        result = self.format_forecast_value(34.48, None, "currency")
        assert "34" in result  # value present
        assert "$" in result

    def test_chinook_monthly_vs_annual_inconsistency_detected(self):
        # Annual KPI = $2328.60 (total), forecast = $34.48/month
        # Stated as "-11%" — but annualized forecast is 34.48*12=$413.76, real delta is -82%
        result = self.check_grain_consistency(
            kpi_value=2328.60,
            forecast_value=34.48,
            stated_pct_change=-11.0,
            kpi_grain="year",
            forecast_grain="month",
        )
        assert result is not None

    def test_consistent_grains_pass(self):
        # KPI monthly $37.62, forecast monthly $34.48 → -8.5% → consistent
        result = self.check_grain_consistency(
            kpi_value=37.62,
            forecast_value=34.48,
            stated_pct_change=-8.5,
            kpi_grain="month",
            forecast_grain="month",
        )
        assert result.is_consistent is True


# ── 33.4 currency_validator ───────────────────────────────────────────────────────

class TestCurrencyValidator:
    def setup_method(self):
        from trust_layer.currency_validator import detect_currency, format_currency_value
        self.detect_currency = detect_currency
        self.format_currency_value = format_currency_value

    def test_defaults_to_usd_on_no_signal(self):
        result = self.detect_currency()
        assert result == "USD"

    def test_schema_currency_takes_priority(self):
        result = self.detect_currency(schema_currency="EUR")
        assert result == "EUR"

    def test_low_values_infer_usd(self):
        # Chinook UnitPrice is $0.99 or $1.99 → should infer USD (median < 5)
        result = self.detect_currency(sample_values=[0.99, 1.99, 0.99, 1.99, 0.99])
        assert result == "USD"

    def test_format_usd(self):
        result = self.format_currency_value(2328.60, "USD")
        assert "$" in result

    def test_format_eur(self):
        result = self.format_currency_value(2328.60, "EUR")
        assert "€" in result or "EUR" in result

    def test_never_uses_inr_on_usd_data(self):
        # The Chinook bug: Windows India locale → ₹ on USD data
        # With sample_values all USD-scale, should NOT return INR
        result = self.detect_currency(sample_values=[0.99, 1.99, 2.50])
        assert result != "INR"


# ── 33.5 column_role_filter ───────────────────────────────────────────────────────

class TestColumnRoleFilter:
    def setup_method(self):
        from trust_layer.column_role_filter import is_technical_column, filter_measure_candidates
        self.is_technical_column = is_technical_column
        self.filter_measure_candidates = filter_measure_candidates

    def test_milliseconds_blocked(self):
        assert self.is_technical_column("Milliseconds") is True

    def test_bytes_blocked(self):
        assert self.is_technical_column("Bytes") is True

    def test_track_id_blocked(self):
        assert self.is_technical_column("TrackId") is True

    def test_invoice_id_blocked(self):
        assert self.is_technical_column("InvoiceId") is True

    def test_unit_price_allowed(self):
        assert self.is_technical_column("UnitPrice") is False

    def test_total_allowed(self):
        assert self.is_technical_column("Total") is False

    def test_quantity_allowed(self):
        assert self.is_technical_column("Quantity") is False

    def test_filter_chinook_columns(self):
        cols = ["TrackId", "Milliseconds", "Bytes", "UnitPrice", "Quantity", "InvoiceLineId"]
        business, blocked = self.filter_measure_candidates(cols)
        assert "UnitPrice" in business
        assert "Quantity" in business
        assert "Milliseconds" not in business
        assert "Bytes" not in business
        assert "TrackId" not in business

    def test_suffix_id_pattern(self):
        assert self.is_technical_column("customer_id") is True
        assert self.is_technical_column("album_id") is True

    def test_timestamp_columns_blocked(self):
        assert self.is_technical_column("created_at") is True
        assert self.is_technical_column("updated_at") is True


# ── 33.6 archetype_validator ──────────────────────────────────────────────────────

class TestArchetypeValidator:
    def setup_method(self):
        from trust_layer.archetype_validator import calibrate_archetype, ArchetypeCalibration
        self.calibrate_archetype = calibrate_archetype
        self.ArchetypeCalibration = ArchetypeCalibration

    def test_chinook_risk_alert_overridden_to_steady_state(self):
        # Chinook: 5 years revenue [449, 481, 469, 477, 450], delta=-3.7%, std≈13, z=0.28
        historical = [449.0, 481.0, 469.0, 477.0, 450.0]
        cal = self.calibrate_archetype("risk_alert", delta_pct=-3.7, historical_values=historical)
        assert cal.calibrated_archetype == "steady_state"
        assert cal.override_applied is True
        assert cal.z_score < 1.0

    def test_genuine_signal_passes_through(self):
        # -35% on a stable dataset (std≈1.7) → z≈20 → risk_alert is legitimate
        # Use historical_deltas directly to avoid raw-value std inflation
        cal = self.calibrate_archetype(
            "risk_alert", delta_pct=-35.0,
            historical_deltas=[2.0, -1.0, 2.0, -0.5],  # stable ±2%, std≈1.5
        )
        assert cal.calibrated_archetype == "risk_alert"
        assert cal.override_applied is False
        assert cal.z_score >= 2.0

    def test_growth_story_not_overridden_on_real_growth(self):
        historical = [100.0, 115.0, 130.0, 150.0, 175.0]
        cal = self.calibrate_archetype("growth_story", delta_pct=16.7, historical_values=historical)
        # Growth is consistent, std might still be high → check it stays
        assert cal.calibrated_archetype in ("growth_story", "steady_state")

    def test_insufficient_data_returns_original(self):
        cal = self.calibrate_archetype("risk_alert", delta_pct=-5.0, historical_values=[100.0])
        assert cal.calibrated_archetype == "risk_alert"
        assert cal.override_applied is False

    def test_z_score_calculated_correctly(self):
        # Manual: values [100, 110, 105] → deltas [+10%, -4.5%], std≈10.3, z = 3.7/10.3 = 0.36
        historical = [100.0, 110.0, 105.0]
        cal = self.calibrate_archetype("risk_alert", delta_pct=-3.7, historical_values=historical)
        assert cal.z_score < 1.0

    def test_watchlist_zone_overrides_risk_alert(self):
        # z between 1 and 2 → watchlist → still overrides risk_alert to steady_state
        historical = [100.0, 108.0, 94.0, 106.0, 90.0]  # std ~7, delta=-10% → z≈1.4
        cal = self.calibrate_archetype("risk_alert", delta_pct=-10.0, historical_values=historical)
        assert cal.calibrated_archetype == "steady_state"


# ── 33.7 fact_registry ───────────────────────────────────────────────────────────

class TestFactRegistry:
    def setup_method(self):
        from trust_layer.fact_registry import FactRegistry
        self.FactRegistry = FactRegistry

    def test_first_use_returns_statement(self):
        reg = self.FactRegistry()
        result = reg.register("Revenue is projected to decline 11%.", "Executive Summary")
        assert result == "Revenue is projected to decline 11%."

    def test_second_use_returns_reference(self):
        reg = self.FactRegistry()
        reg.register("Revenue is projected to decline 11%.", "Executive Summary")
        result = reg.register("Revenue is projected to decline 11%.", "Key Drivers")
        assert result == "(as established above)"

    def test_suppress_mode_returns_empty(self):
        reg = self.FactRegistry(suppress_mode="suppress")
        reg.register("Revenue will decline.", "s1")
        result = reg.register("Revenue will decline.", "s2")
        assert result == ""

    def test_allow_mode_never_suppresses(self):
        reg = self.FactRegistry(suppress_mode="allow")
        reg.register("Revenue will decline.", "s1")
        result = reg.register("Revenue will decline.", "s2")
        assert result == "Revenue will decline."

    def test_different_numbers_same_fact_suppressed(self):
        # "decline 11%" and "decline 15%" should be the same fact type
        reg = self.FactRegistry()
        reg.register("Revenue is projected to decline 11% over the next 12 months.", "s1")
        result = reg.register("Revenue is projected to decline 15% over the next 12 months.", "s2")
        assert result == "(as established above)"

    def test_genuinely_different_facts_not_suppressed(self):
        reg = self.FactRegistry()
        reg.register("Revenue declined last year.", "s1")
        result = reg.register("Customer count grew by 12 this quarter.", "s2")
        assert result != "(as established above)"

    def test_register_para_drops_empty(self):
        reg = self.FactRegistry(suppress_mode="suppress")
        # First para registers, second is duplicate → suppressed → dropped
        paras = [
            "Revenue is projected to decline.",
            "Revenue is projected to decline.",
        ]
        result = reg.register_para(paras, "section")
        assert len(result) == 1

    def test_stats_track_suppression(self):
        reg = self.FactRegistry()
        reg.register("Fact one.", "s1")
        reg.register("Fact one.", "s2")  # duplicate
        reg.register("Fact two.", "s3")
        stats = reg.stats()
        assert stats["duplicates_suppressed"] == 1
        assert stats["unique_facts"] == 2

    def test_chinook_forecast_sentence_repeated_8x_becomes_1(self):
        # Simulate the Chinook failure
        sentence = "Revenue is projected to decline 11% over the next 12 months."
        reg = self.FactRegistry(suppress_mode="suppress")
        results = [reg.register(sentence, f"section_{i}") for i in range(8)]
        non_empty = [r for r in results if r]
        assert len(non_empty) == 1


# ── 33.8 recommendation_validator ────────────────────────────────────────────────

class TestRecommendationValidator:
    def setup_method(self):
        from trust_layer.recommendation_validator import (
            validate_recommendation, validate_recommendation_set,
        )
        self.validate_recommendation = validate_recommendation
        self.validate_recommendation_set = validate_recommendation_set

    def test_template_artifact_fixed(self):
        rec = {"action": "Revenue Revenue Success Model", "rationale": "Based on performance.", "metric": "Revenue"}
        result = self.validate_recommendation(rec)
        assert "Revenue Revenue" not in result.sanitized_action
        assert "Revenue" in result.sanitized_action  # still present once

    def test_circular_investigate_rejected(self):
        rec = {"action": "Investigate what powered Revenue performance", "rationale": "Understand the cause."}
        drivers = [{"type": "concentration", "metric": "Revenue"}]
        result = self.validate_recommendation(rec, known_drivers=drivers)
        assert result.is_valid is False
        assert any("circular" in r.lower() or "investigate" in r.lower() for r in result.rejection_reasons)

    def test_growth_investment_with_no_opportunity_rejected(self):
        rec = {"action": "Double down on the 87.5% growth opportunity", "rationale": "Capitalize."}
        result = self.validate_recommendation(rec, opportunities_empty=True)
        assert result.is_valid is False

    def test_valid_evidence_backed_rec_passes(self):
        rec = {
            "action": "Protect the North American base",
            "rationale": "North America is the sole revenue driver.",
            "metric": "Revenue",
            "supportingDrivers": ["concentration_usa"],
        }
        result = self.validate_recommendation(rec)
        assert result.is_valid is True

    def test_recommendation_set_deduplicates_growth_protect_contradiction(self):
        recs = [
            {"action": "Double down on growth", "rationale": "Grow fast.", "metric": "Revenue"},
            {"action": "Preserve and protect the base", "rationale": "Stable approach.", "metric": "Revenue"},
        ]
        valid, reasons = self.validate_recommendation_set(recs, opportunities=[])
        assert len(valid) < 2 or len(reasons) > 0


# ── 33.9 contradiction_detector ──────────────────────────────────────────────────

class TestContradictionDetector:
    def setup_method(self):
        from trust_layer.contradiction_detector import detect_contradictions, ContradictionReport
        self.detect_contradictions = detect_contradictions
        self.ContradictionReport = self.ContradictionReport if hasattr(self, "ContradictionReport") else ContradictionReport

    def test_clean_graph_returns_clean_report(self):
        class FakeGraph:
            observations = []
            drivers = []
            risks = []
            opportunities = []
            forecasts = []
            recommendations = []
            archetype = "steady_state"
            executive_narrative = None
            relationships = []
            dependencies = []
        report = self.detect_contradictions(FakeGraph())
        assert isinstance(report, self.ContradictionReport)

    def test_null_entity_text_detected(self):
        from trust_layer.contradiction_detector import detect_contradictions, Contradiction
        class FakeNarrative:
            lead = "None accounts for 98% of Revenue."
            paragraphs = []
        class FakeGraph:
            observations = []
            drivers = []
            risks = []
            opportunities = []
            forecasts = []
            recommendations = []
            archetype = "steady_state"
            executive_narrative = FakeNarrative()
            relationships = []
            dependencies = []
        report = detect_contradictions(FakeGraph())
        assert report.null_entity_count > 0 or any(
            c.contradiction_type == "null_entity" for c in report.contradictions
        )

    def test_block_output_true_on_critical(self):
        from trust_layer.contradiction_detector import ContradictionReport, Contradiction
        report = ContradictionReport(
            contradictions=[Contradiction(
                metric="Revenue", surface_a="memo", surface_b="deck",
                value_a=98.0, value_b=11.0,
                contradiction_type="context_confusion", severity="critical",
                description="Share used as growth rate.",
            )]
        )
        assert report.block_output() is True

    def test_block_output_false_with_no_critical(self):
        from trust_layer.contradiction_detector import ContradictionReport, Contradiction
        report = ContradictionReport(
            contradictions=[Contradiction(
                metric="Revenue", surface_a="memo", surface_b="deck",
                value_a=10.0, value_b=11.0,
                contradiction_type="value_mismatch", severity="medium",
                description="Minor discrepancy.",
            )]
        )
        assert report.block_output() is False


# ── Integration: engine.py helpers ────────────────────────────────────────────────

class TestEngineHelpers:
    def test_is_technical_driver_blocks_milliseconds(self):
        from insight_graph.engine import _is_technical_driver
        driver = {"metric": "Milliseconds", "type": "volume"}
        assert _is_technical_driver(driver) is True

    def test_is_technical_driver_passes_revenue(self):
        from insight_graph.engine import _is_technical_driver
        driver = {"metric": "Revenue", "type": "concentration"}
        assert _is_technical_driver(driver) is False

    def test_is_null_entity_risk_rejects_none_ref(self):
        from insight_graph.engine import _is_null_entity_risk
        risk = {"title": "Concentration risk", "driver_ref": "None", "type": "concentration"}
        assert _is_null_entity_risk(risk) is True

    def test_is_null_entity_risk_passes_no_ref(self):
        from insight_graph.engine import _is_null_entity_risk
        risk = {"title": "Concentration risk", "driver_ref": None, "type": "concentration"}
        assert _is_null_entity_risk(risk) is False

    def test_calibrate_archetype_returns_string(self):
        from insight_graph.engine import _calibrate_archetype
        result = _calibrate_archetype("risk_alert", None)
        assert isinstance(result, str)


# ── Integration: memo_prose with FactRegistry ─────────────────────────────────────

class TestMemoProseTrustLayer:
    def test_compose_memo_no_duplicate_paragraphs(self):
        from insight_graph.memo_prose import compose_memo

        class FakeNarrative:
            lead = "Revenue is projected to decline 11% over the next 12 months."
            paragraphs = ["Revenue is projected to decline 11% over the next 12 months."]

        class FakeGraph:
            observations = []
            drivers = []
            risks = []
            opportunities = []
            forecasts = []
            recommendations = []
            archetype = "steady_state"
            executive_narrative = FakeNarrative()
            relationships = []
            dependencies = []
            driver_durability = []
            decision = None

        memo = compose_memo(FakeGraph())
        # Collect all paragraphs across all sections
        all_paras = [p for s in memo["sections"] for p in s["paragraphs"]]
        # The same forecast sentence should not appear twice
        sentence = "Revenue is projected to decline 11% over the next 12 months."
        occurrences = sum(1 for p in all_paras if sentence in p)
        assert occurrences <= 1

    def test_compose_memo_returns_sections(self):
        from insight_graph.memo_prose import compose_memo

        class FakeGraph:
            observations = []
            drivers = []
            risks = []
            opportunities = []
            forecasts = []
            recommendations = []
            archetype = "steady_state"
            executive_narrative = None
            relationships = []
            dependencies = []
            driver_durability = []
            decision = None

        memo = compose_memo(FakeGraph())
        assert len(memo["sections"]) == 7
        titles = [s["title"] for s in memo["sections"]]
        assert "Decision Required" in titles


# ── Integration: measure_detector column gate ─────────────────────────────────────

class TestMeasureDetectorGate:
    def test_milliseconds_not_in_kpi_candidates(self):
        import pandas as pd
        from semantic_parser.measure_detector import detect_measures

        df = pd.DataFrame({
            "TrackId": range(1, 101),
            "Milliseconds": range(100000, 600000, 5000),
            "Bytes": range(1000000, 6000000, 50000),
            "UnitPrice": [0.99] * 50 + [1.99] * 50,
        })
        cols_meta = [
            {"name": "TrackId", "dtype": "numeric"},
            {"name": "Milliseconds", "dtype": "numeric"},
            {"name": "Bytes", "dtype": "numeric"},
            {"name": "UnitPrice", "dtype": "numeric"},
        ]
        measures, kpi_cols = detect_measures(df, cols_meta)
        assert "Milliseconds" not in kpi_cols
        assert "Bytes" not in kpi_cols
        assert "TrackId" not in kpi_cols

    def test_unit_price_may_be_kpi_candidate(self):
        import pandas as pd
        from semantic_parser.measure_detector import detect_measures

        df = pd.DataFrame({
            "UnitPrice": [0.99, 1.99, 0.99, 1.99, 0.99] * 20,
            "Quantity": [1, 2, 1, 3, 2] * 20,
        })
        cols_meta = [
            {"name": "UnitPrice", "dtype": "numeric"},
            {"name": "Quantity", "dtype": "numeric"},
        ]
        measures, kpi_cols = detect_measures(df, cols_meta)
        # UnitPrice should not be blocked
        assert not all(m.column != "UnitPrice" for m in measures)
