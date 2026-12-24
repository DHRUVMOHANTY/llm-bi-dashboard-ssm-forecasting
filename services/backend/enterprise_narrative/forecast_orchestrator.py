"""
Phase 26 S1 — Forecast Orchestrator: single entry point for all Mamba SSM calls.

Every surface (dashboard, presentation, memo, studio) imports from here instead
of calling forecast_semantic directly. This gives us:

  1. ForecastResult — superset of ForecastConfidence with scenario analysis fields
     (best/worst case from the Mamba confidence interval). Drop-in replacement
     wherever ForecastConfidence is expected.

  2. ForecastOrchestrator — session-level cache that prevents the same
     (config, metric, grain, horizon) from triggering two Mamba calls within a
     single generation pipeline. The analytics_cache inside forecast_semantic
     already handles cross-request deduplication; this cache covers the
     within-request case (e.g., studio generating both a dashboard and a
     presentation for the same source in one call).

  3. Module-level `orchestrator` singleton — import once, share everywhere.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
from typing import Any

from pydantic import Field

from dashboard_intelligence.forecast_confidence import (
    ForecastConfidence,
    build_forecast_confidence,
)


# ---------------------------------------------------------------------------
# Extended model
# ---------------------------------------------------------------------------

class ForecastResult(ForecastConfidence):
    """ForecastConfidence + scenario analysis fields for Phase 26 narrative engine.

    `scenario_best` and `scenario_worst` are the Mamba confidence interval
    bounds at the final forecast step — the best/worst case an executive should
    reason about, not an optimistic or pessimistic model assumption.

    Backward-compatible: every caller that typed ForecastConfidence still works
    because ForecastResult is a strict subclass with all fields defaulted.
    """
    scenario_best: float | None = Field(
        default=None,
        description="Best-case projected value (upper confidence bound at horizon).",
    )
    scenario_worst: float | None = Field(
        default=None,
        description="Worst-case projected value (lower confidence bound at horizon).",
    )

    @classmethod
    def from_confidence(cls, fc: ForecastConfidence) -> "ForecastResult":
        """Upcast ForecastConfidence → ForecastResult, deriving scenario bounds."""
        data = fc.model_dump()
        if fc.upper:
            data["scenario_best"] = round(fc.upper[-1], 2)
        if fc.lower:
            data["scenario_worst"] = round(fc.lower[-1], 2)
        return cls(**data)


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

class ForecastOrchestrator:
    """Cached, deduplicated forecast entry point for all surfaces.

    Thread / async safety: Python's asyncio runs in a single thread, so dict
    reads/writes are safe without a lock. Concurrent requests for the *same*
    key both hit analytics_cache inside forecast_semantic (which is idempotent),
    so duplicate Mamba calls are benign even in the rare concurrent case.
    """

    def __init__(self) -> None:
        # key → ForecastResult; scoped to this process lifetime.
        self._cache: dict[str, ForecastResult] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def get_forecast(
        self,
        config: Any,
        measure: str,
        *,
        grain: str = "month",
        horizon: int = 12,
    ) -> ForecastResult:
        """Forecast a single measure — returns cached result if computed this session."""
        chash = self._config_hash(config)
        key = self._key(chash, measure, grain, horizon)
        if key in self._cache:
            return self._cache[key]
        results = await self.get_forecasts(config, [measure], grain=grain, horizon=horizon)
        return results.get(measure, _unavailable(measure, grain, horizon))

    async def get_forecasts(
        self,
        config: Any,
        measures: list[str],
        *,
        grain: str = "month",
        horizon: int = 12,
    ) -> dict[str, ForecastResult]:
        """Forecast multiple measures concurrently — cache hits skip Mamba entirely."""
        from connector_forecasting import forecast_semantic

        chash = self._config_hash(config)
        out: dict[str, ForecastResult] = {}
        needed: list[str] = []

        for m in measures:
            if not m:
                continue
            key = self._key(chash, m, grain, horizon)
            if key in self._cache:
                out[m] = self._cache[key]
            else:
                needed.append(m)

        # Deduplicate — the same metric could appear twice in the input list.
        seen: set[str] = set()
        needed = [m for m in needed if not (m in seen or seen.add(m))]  # type: ignore[func-returns-value]

        if not needed:
            return out

        async def _one(m: str) -> tuple[str, ForecastResult]:
            try:
                res = await forecast_semantic(config, m, time_grain=grain, horizon=horizon)
                series = res.series[0] if res.series else None
            except Exception as exc:
                return m, _unavailable(m, grain, horizon, reason=f"forecast unavailable: {exc}")
            if series is None:
                return m, _unavailable(m, grain, horizon, reason="no series produced")
            fc = build_forecast_confidence(m, grain, horizon, series)
            return m, ForecastResult.from_confidence(fc)

        pairs: list[tuple[str, ForecastResult]] = list(
            await asyncio.gather(*[_one(m) for m in needed])
        )
        for m, result in pairs:
            key = self._key(chash, m, grain, horizon)
            self._cache[key] = result
            out[m] = result

        return out

    def clear(self, config: Any | None = None) -> None:
        """Evict cached results — all entries if config is None, else only for that config."""
        if config is None:
            self._cache.clear()
            return
        chash = self._config_hash(config)
        self._cache = {k: v for k, v in self._cache.items() if not k.startswith(f"{chash}:")}

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    @staticmethod
    def _key(config_hash: str, measure: str, grain: str, horizon: int) -> str:
        return f"{config_hash}:{measure}:{grain}:{horizon}"

    @staticmethod
    def _config_hash(config: Any) -> str:
        try:
            dumped = dict(config.model_dump())
            dumped.pop("password", None)   # never hash secrets
            raw = json.dumps(dumped, sort_keys=True, default=str)
        except Exception:
            raw = str(config)
        return hashlib.sha256(raw.encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _unavailable(
    measure: str, grain: str, horizon: int, *, reason: str = "forecast unavailable"
) -> ForecastResult:
    return ForecastResult(
        measure=measure, grain=grain, horizon=horizon,
        renderable=False, reason=reason,
    )


# ---------------------------------------------------------------------------
# Module-level singleton — import `orchestrator` everywhere instead of
# constructing ForecastOrchestrator directly.
# ---------------------------------------------------------------------------
orchestrator = ForecastOrchestrator()
