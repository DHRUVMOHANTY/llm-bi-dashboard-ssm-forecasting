import uuid
from datetime import datetime

import aiofiles
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import orchestration.transformer_client as transformer_client
from database import get_db
from dataset_parser.parser import parse_file
from models.analysis import Analysis
from models.dataset import Dataset

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


class AnalysisRequest(BaseModel):
    dataset_id: uuid.UUID
    prompt: str
    analysis_type: str = "general"
    sample_rows: int = 20


class AnalysisResponse(BaseModel):
    id: uuid.UUID
    dataset_id: uuid.UUID
    analysis_type: str
    prompt: str
    result: dict | None
    status: str
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}


@router.post("", response_model=AnalysisResponse)
async def trigger_analysis(req: AnalysisRequest, db: AsyncSession = Depends(get_db)):
    dataset = await db.get(Dataset, req.dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    if dataset.status != "ready":
        raise HTTPException(400, "Dataset is not ready")

    record = Analysis(
        dataset_id=req.dataset_id,
        analysis_type=req.analysis_type,
        prompt=req.prompt,
        status="running",
    )
    db.add(record)
    await db.flush()

    try:
        async with aiofiles.open(dataset.file_path, "rb") as f:
            content = await f.read()
        df = parse_file(content, dataset.original_filename)
        sample = df.head(req.sample_rows).fillna("").to_dict(orient="records")

        result = await transformer_client.analyze(sample, req.prompt, req.analysis_type)
        record.result = result
        record.status = "complete"
        record.completed_at = datetime.utcnow()
    except Exception as exc:
        record.status = "error"
        record.error_message = repr(exc)[:1000]

    await db.commit()
    await db.refresh(record)
    return record


@router.get("/{analysis_id}", response_model=AnalysisResponse)
async def get_analysis(analysis_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    record = await db.get(Analysis, analysis_id)
    if not record:
        raise HTTPException(404, "Analysis not found")
    return record


@router.get("", response_model=list[AnalysisResponse])
async def list_analyses(
    dataset_id: uuid.UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    q = select(Analysis).order_by(Analysis.created_at.desc())
    if dataset_id:
        q = q.where(Analysis.dataset_id == dataset_id)
    result = await db.execute(q)
    return result.scalars().all()
