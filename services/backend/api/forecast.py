"""
Stateless forecast endpoint for dashboard widget inference.
Accepts raw time_series directly — no dataset_id, no DB required.
Separate from /api/forecasting which is the dataset-upload, DB-persisted path.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

import orchestration.forecasting_client as forecasting_client

router = APIRouter(prefix="/api", tags=["forecast"])


class WidgetForecastRequest(BaseModel):
    model_config = {"protected_namespaces": ()}

    time_series: list[float] = Field(..., min_length=4)
    horizon: int = Field(6, ge=1, le=365)
    target_column: str = "value"
    model_type: str = "mamba"


class WidgetForecastResponse(BaseModel):
    forecast: list[float]
    lower: list[float]
    upper: list[float]
    model: str
    horizon: int
    input_length: int
    train_loss: float | None
    mamba_available: bool


@router.post("/forecast", response_model=WidgetForecastResponse)
async def widget_forecast(req: WidgetForecastRequest) -> WidgetForecastResponse:
    """
    Stateless Mamba SSM inference for dashboard ForecastWidgets.
    Takes a raw time series and returns forecast + confidence bands.
    No Postgres dependency — safe even if DB is unavailable.
    """
    try:
        result = await forecasting_client.forecast(
            time_series=req.time_series,
            horizon=req.horizon,
            target_column=req.target_column,
            model_type=req.model_type,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Forecasting service error: {exc}",
        )

    return WidgetForecastResponse(
        forecast=result["forecast"],
        lower=result["confidence_lower"],
        upper=result["confidence_upper"],
        model=result.get("model", "mamba"),
        horizon=result["horizon"],
        input_length=result["input_length"],
        train_loss=result.get("train_loss"),
        mamba_available=result.get("mamba_available", False),
    )
