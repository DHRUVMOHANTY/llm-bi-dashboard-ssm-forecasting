import uuid
from datetime import datetime

import aiofiles
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import orchestration.forecasting_client as forecasting_client
from database import get_db
from dataset_parser.parser import parse_file
from models.dataset import Dataset
from models.forecast import Forecast
from schema_engine.column_classifier import find_time_series_candidates

router = APIRouter(prefix="/api/forecasting", tags=["forecasting"])


class ForecastRequest(BaseModel):
    model_config = {"protected_namespaces": ()}

    dataset_id: uuid.UUID
    target_column: str
    date_column: str | None = None
    horizon: int = 12
    model_type: str = "mamba"


class ForecastResponse(BaseModel):
    id: uuid.UUID
    dataset_id: uuid.UUID
    target_column: str
    date_column: str | None
    horizon: int
    model_type: str
    result: dict | None
    status: str
    created_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}


@router.post("", response_model=ForecastResponse)
async def trigger_forecast(req: ForecastRequest, db: AsyncSession = Depends(get_db)):
    dataset = await db.get(Dataset, req.dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    if dataset.status != "ready":
        raise HTTPException(400, "Dataset is not ready")

    candidates = find_time_series_candidates(dataset.columns_metadata)
    if req.target_column not in candidates:
        raise HTTPException(
            400,
            f"'{req.target_column}' is not a numeric column. "
            f"Available: {candidates}",
        )

    record = Forecast(
        dataset_id=req.dataset_id,
        target_column=req.target_column,
        date_column=req.date_column,
        horizon=req.horizon,
        model_type=req.model_type,
        status="running",
    )
    db.add(record)
    await db.flush()

    try:
        async with aiofiles.open(dataset.file_path, "rb") as f:
            content = await f.read()
        df = parse_file(content, dataset.original_filename)
        time_series = df[req.target_column].dropna().tolist()

        result = await forecasting_client.forecast(
            time_series=time_series,
            horizon=req.horizon,
            target_column=req.target_column,
            model_type=req.model_type,
        )
        record.result = result
        record.status = "complete"
        record.completed_at = datetime.utcnow()
    except Exception as exc:
        record.status = "error"
        record.error_message = str(exc)

    await db.commit()
    await db.refresh(record)
    return record


@router.get("/{forecast_id}", response_model=ForecastResponse)
async def get_forecast(forecast_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    record = await db.get(Forecast, forecast_id)
    if not record:
        raise HTTPException(404, "Forecast not found")
    return record


@router.get("", response_model=list[ForecastResponse])
async def list_forecasts(
    dataset_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    q = select(Forecast).order_by(Forecast.created_at.desc())
    if dataset_id:
        q = q.where(Forecast.dataset_id == dataset_id)
    result = await db.execute(q)
    return result.scalars().all()
