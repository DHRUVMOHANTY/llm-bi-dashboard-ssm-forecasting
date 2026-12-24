"""
Phase 26 S1 — tests for ForecastOrchestrator and ForecastResult.
"""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from dashboard_intelligence.forecast_confidence import ForecastConfidence
from enterprise_narrative.forecast_orchestrator import (
    ForecastOrchestrator,
    ForecastResult,
    _unavailable,
)


# ── Fixtures ─────────────────────────────────────────────────────────────────

def _make_fc(
    measure: str = "Revenue",
    quality: float = 0.80,
    upper_end: float = 1200.0,
    lower_end: float = 800.0,
) -> ForecastConfidence:
    return ForecastConfidence(
        measure=measure,
        horizon=12,
        grain="month",
        projected_value=1000.0,
        projected_growth_pct=10.0,
        confidence=quality,
        forecast_quality=quality,
        quality_label="high",
        history_points=18,
        model="mamba",
        renderable=True,
        reason="18 periods of history, high reliability",
        historical=[float(i * 100) for i in range(1, 19)],
        forecast=[float(1000 + i * 5) for i in range(12)],
        lower=[lower_end] * 12,
        upper=[upper_end] * 12,
        labels=[f"2024-{i:02d}" for i in range(1, 31)],
    )


def _make_series(forecast: list[float] | None = None):
    s = MagicMock()
    s.historical = [float(i * 100) for i in range(1, 19)]
    s.history_labels = [f"2024-{i:02d}" for i in range(1, 19)]
    s.forecast = forecast or [1000.0 + i * 5 for i in range(12)]
    s.forecast_labels = [f"2025-{i:02d}" for i in range(1, 13)]
    s.lower = [800.0] * 12
    s.upper = [1200.0] * 12
    s.model = "mamba"
    s.note = None
    return s


def _make_connector_result(measure: str = "Revenue", forecast: list[float] | None = None):
    r = MagicMock()
    r.series = [_make_series(forecast)]
    return r


# ── ForecastResult ────────────────────────────────────────────────────────────

class TestForecastResult:
    def test_is_subclass_of_forecast_confidence(self):
        fr = ForecastResult(measure="Revenue", horizon=12, grain="month")
        assert isinstance(fr, ForecastConfidence)

    def test_scenario_fields_default_none(self):
        fr = ForecastResult(measure="Revenue", horizon=12, grain="month")
        assert fr.scenario_best is None
        assert fr.scenario_worst is None

    def test_from_confidence_copies_all_fields(self):
        fc = _make_fc()
        fr = ForecastResult.from_confidence(fc)
        assert fr.measure == fc.measure
        assert fr.projected_value == fc.projected_value
        assert fr.historical == fc.historical
        assert fr.forecast == fc.forecast

    def test_from_confidence_derives_scenarios_from_bounds(self):
        fc = _make_fc(upper_end=1250.0, lower_end=780.0)
        fr = ForecastResult.from_confidence(fc)
        assert fr.scenario_best == 1250.0
        assert fr.scenario_worst == 780.0

    def test_from_confidence_no_bounds_leaves_scenarios_none(self):
        fc = ForecastConfidence(measure="X", horizon=6, grain="month", renderable=False)
        fr = ForecastResult.from_confidence(fc)
        assert fr.scenario_best is None
        assert fr.scenario_worst is None

    def test_unavailable_helper(self):
        fr = _unavailable("Orders", "month", 6, reason="service down")
        assert fr.renderable is False
        assert fr.reason == "service down"
        assert fr.measure == "Orders"


# ── ForecastOrchestrator ──────────────────────────────────────────────────────

class TestForecastOrchestrator:
    def _orch(self) -> ForecastOrchestrator:
        return ForecastOrchestrator()

    def _config(self, name: str = "test_db") -> MagicMock:
        cfg = MagicMock()
        cfg.model_dump.return_value = {"kind": "sqlite", "source_name": name}
        return cfg

    @pytest.mark.asyncio
    async def test_get_forecast_calls_mamba(self):
        orch = self._orch()
        cfg = self._config()
        mock_result = _make_connector_result("Revenue")

        with patch("connector_forecasting.forecast_semantic", new=AsyncMock(return_value=mock_result)):
            fr = await orch.get_forecast(cfg, "Revenue")

        assert isinstance(fr, ForecastResult)
        assert fr.measure == "Revenue"
        assert fr.renderable is True

    @pytest.mark.asyncio
    async def test_get_forecast_caches_result(self):
        orch = self._orch()
        cfg = self._config()
        mock_result = _make_connector_result("Revenue")

        with patch("connector_forecasting.forecast_semantic", new=AsyncMock(return_value=mock_result)) as mock_fn:
            fr1 = await orch.get_forecast(cfg, "Revenue")
            fr2 = await orch.get_forecast(cfg, "Revenue")

        # Mamba should only be called once — second hit returns from cache.
        assert mock_fn.call_count == 1
        assert fr1 is fr2

    @pytest.mark.asyncio
    async def test_get_forecasts_deduplicates_measures(self):
        orch = self._orch()
        cfg = self._config()
        revenue_result = _make_connector_result("Revenue")
        orders_result = _make_connector_result("Orders")

        call_log: list[str] = []

        async def fake_semantic(config, measure, **kwargs):
            call_log.append(measure)
            if measure == "Revenue":
                return revenue_result
            return orders_result

        with patch("connector_forecasting.forecast_semantic", new=fake_semantic):
            results = await orch.get_forecasts(cfg, ["Revenue", "Orders", "Revenue"])

        # Revenue deduped — only 2 Mamba calls, not 3.
        assert call_log.count("Revenue") == 1
        assert set(results.keys()) == {"Revenue", "Orders"}

    @pytest.mark.asyncio
    async def test_second_surface_hits_cache_not_mamba(self):
        orch = self._orch()
        cfg = self._config()
        mock_result = _make_connector_result("Revenue")

        with patch("connector_forecasting.forecast_semantic", new=AsyncMock(return_value=mock_result)) as mock_fn:
            # Simulate dashboard generating forecast first.
            await orch.get_forecasts(cfg, ["Revenue"], grain="month", horizon=12)
            # Simulate presentation requesting the same metric — should be cached.
            fr = await orch.get_forecast(cfg, "Revenue", grain="month", horizon=12)

        assert mock_fn.call_count == 1
        assert fr.renderable is True

    @pytest.mark.asyncio
    async def test_different_grain_is_separate_cache_entry(self):
        orch = self._orch()
        cfg = self._config()
        mock_result = _make_connector_result("Revenue")

        with patch("connector_forecasting.forecast_semantic", new=AsyncMock(return_value=mock_result)) as mock_fn:
            await orch.get_forecast(cfg, "Revenue", grain="month", horizon=12)
            await orch.get_forecast(cfg, "Revenue", grain="quarter", horizon=12)

        # Different grain → different key → two Mamba calls.
        assert mock_fn.call_count == 2

    @pytest.mark.asyncio
    async def test_mamba_exception_returns_unavailable(self):
        orch = self._orch()
        cfg = self._config()

        async def boom(*args, **kwargs):
            raise RuntimeError("service unavailable")

        with patch("connector_forecasting.forecast_semantic", new=boom):
            fr = await orch.get_forecast(cfg, "Revenue")

        assert fr.renderable is False
        assert "service unavailable" in fr.reason

    @pytest.mark.asyncio
    async def test_empty_series_returns_unavailable(self):
        orch = self._orch()
        cfg = self._config()
        mock_result = MagicMock()
        mock_result.series = []

        with patch("connector_forecasting.forecast_semantic", new=AsyncMock(return_value=mock_result)):
            fr = await orch.get_forecast(cfg, "Revenue")

        assert fr.renderable is False

    def test_clear_all(self):
        orch = self._orch()
        orch._cache["abc:Revenue:month:12"] = ForecastResult(measure="Revenue", horizon=12, grain="month")
        orch._cache["abc:Orders:month:12"] = ForecastResult(measure="Orders", horizon=12, grain="month")
        orch.clear()
        assert len(orch._cache) == 0

    def test_clear_specific_config(self):
        orch = self._orch()
        cfg = self._config("db_a")
        chash = orch._config_hash(cfg)
        orch._cache[f"{chash}:Revenue:month:12"] = ForecastResult(measure="Revenue", horizon=12, grain="month")
        orch._cache["other_hash:Revenue:month:12"] = ForecastResult(measure="Revenue", horizon=12, grain="month")
        orch.clear(cfg)
        # Only the other_hash entry survives.
        assert len(orch._cache) == 1
        assert f"{chash}:Revenue:month:12" not in orch._cache

    def test_scenario_fields_populated_after_get_forecast(self):
        orch = self._orch()
        cfg = self._config()
        mock_result = _make_connector_result("Revenue")

        async def run():
            with patch("connector_forecasting.forecast_semantic", new=AsyncMock(return_value=mock_result)):
                return await orch.get_forecast(cfg, "Revenue")

        fr = asyncio.run(run())
        assert fr.scenario_best == 1200.0
        assert fr.scenario_worst == 800.0

    def test_config_hash_excludes_password(self):
        orch = self._orch()
        cfg_with = MagicMock()
        cfg_with.model_dump.return_value = {"kind": "postgres", "source_name": "db", "password": "secret"}
        cfg_without = MagicMock()
        cfg_without.model_dump.return_value = {"kind": "postgres", "source_name": "db"}
        # Both should hash to the same value (password excluded).
        assert orch._config_hash(cfg_with) == orch._config_hash(cfg_without)

    @pytest.mark.asyncio
    async def test_get_forecasts_empty_list(self):
        orch = self._orch()
        cfg = self._config()
        results = await orch.get_forecasts(cfg, [])
        assert results == {}
