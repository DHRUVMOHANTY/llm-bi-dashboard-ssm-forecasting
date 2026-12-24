from typing import Any

import httpx
from config import get_settings

_settings = get_settings()
_TIMEOUT = httpx.Timeout(120.0)


async def forecast(
    time_series: list[float],
    horizon: int,
    target_column: str,
    model_type: str = "mamba",
) -> dict[str, Any]:
    payload = {
        "time_series": time_series,
        "horizon": horizon,
        "target_column": target_column,
        "model_type": model_type,
    }
    async with httpx.AsyncClient(base_url=_settings.forecasting_url, timeout=_TIMEOUT) as client:
        response = await client.post("/forecast", json=payload)
        response.raise_for_status()
        return response.json()


async def health_check() -> dict[str, Any]:
    async with httpx.AsyncClient(
        base_url=_settings.forecasting_url, timeout=httpx.Timeout(5.0)
    ) as client:
        response = await client.get("/health")
        response.raise_for_status()
        return response.json()
