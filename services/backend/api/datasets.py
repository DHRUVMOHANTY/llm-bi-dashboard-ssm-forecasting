import os
import uuid
from datetime import datetime

import aiofiles
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from database import get_db
from dataset_parser.parser import get_file_type, parse_file
from dataset_parser.schema_detector import detect_schema
from models.dataset import Dataset
from schema_engine.column_classifier import (
    classify_columns,
    find_date_column,
    find_time_series_candidates,
)
from semantic_parser import run_semantic_parse, SemanticMetadata
from prompt_builder import build_prompts, PromptPackage

router = APIRouter(prefix="/api/datasets", tags=["datasets"])
_settings = get_settings()


class DatasetResponse(BaseModel):
    id: uuid.UUID
    name: str
    original_filename: str
    file_type: str
    row_count: int
    column_count: int
    columns_metadata: list
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


@router.post("/upload", response_model=DatasetResponse)
async def upload_dataset(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    content = await file.read()
    if len(content) / (1024 * 1024) > _settings.max_upload_size_mb:
        raise HTTPException(400, f"File exceeds {_settings.max_upload_size_mb} MB limit")

    file_type = get_file_type(file.filename)
    if file_type == "unknown":
        raise HTTPException(400, "Unsupported file type. Use CSV, Excel (.xlsx/.xls), or JSON.")

    dataset = Dataset(
        name=file.filename.rsplit(".", 1)[0],
        original_filename=file.filename,
        file_type=file_type,
        status="uploading",
    )
    db.add(dataset)
    await db.flush()

    os.makedirs(_settings.upload_dir, exist_ok=True)
    file_path = os.path.join(_settings.upload_dir, f"{dataset.id}_{file.filename}")
    async with aiofiles.open(file_path, "wb") as f:
        await f.write(content)

    try:
        df = parse_file(content, file.filename)
        dataset.columns_metadata = detect_schema(df)
        dataset.row_count = len(df)
        dataset.column_count = len(df.columns)
        dataset.file_path = file_path
        dataset.status = "ready"
    except Exception as exc:
        dataset.status = "error"
        dataset.error_message = str(exc)

    await db.commit()
    await db.refresh(dataset)
    return dataset


@router.get("", response_model=list[DatasetResponse])
async def list_datasets(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Dataset).order_by(Dataset.created_at.desc()))
    return result.scalars().all()


@router.get("/{dataset_id}", response_model=DatasetResponse)
async def get_dataset(dataset_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    return dataset


@router.delete("/{dataset_id}")
async def delete_dataset(dataset_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    if dataset.file_path and os.path.exists(dataset.file_path):
        os.remove(dataset.file_path)
    await db.delete(dataset)
    await db.commit()
    return {"deleted": str(dataset_id)}


@router.get("/{dataset_id}/semantic", response_model=SemanticMetadata)
async def semantic_parse(
    dataset_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """
    Run the semantic parser on an uploaded dataset.
    Returns typed business intelligence metadata:
    measures, dimensions, KPI candidates, forecast candidates,
    viz recommendations, narrative signals.
    No DB writes — pure computation on the stored file.
    """
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    if dataset.status != "ready" or not dataset.file_path:
        raise HTTPException(400, "Dataset is not ready")

    async with aiofiles.open(dataset.file_path, "rb") as f:
        content = await f.read()

    df = parse_file(content, dataset.original_filename)
    metadata = run_semantic_parse(df, dataset.columns_metadata, dataset_id=str(dataset_id))
    return metadata


@router.get("/{dataset_id}/prompts", response_model=PromptPackage)
async def preview_prompts(
    dataset_id: uuid.UUID,
    mode: str = "dashboard",
    verbosity: str = "medium",
    user_intent: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """
    Preview the full PromptPackage for a dataset without firing the transformer.
    Used to validate prompt quality before schema generation.
    mode: "dashboard" | "presentation"
    verbosity: "minimal" | "medium" | "detailed"
    """
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    if dataset.status != "ready" or not dataset.file_path:
        raise HTTPException(400, "Dataset is not ready")

    async with aiofiles.open(dataset.file_path, "rb") as f:
        content = await f.read()

    df = parse_file(content, dataset.original_filename)
    metadata = run_semantic_parse(df, dataset.columns_metadata, dataset_id=str(dataset_id))
    package = build_prompts(
        metadata=metadata,
        mode=mode,
        user_intent=user_intent,
        verbosity=verbosity,
    )
    return package


@router.get("/{dataset_id}/preview")
async def preview_dataset(
    dataset_id: uuid.UUID,
    rows: int = Query(50, le=500),
    db: AsyncSession = Depends(get_db),
):
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    if dataset.status != "ready" or not dataset.file_path:
        raise HTTPException(400, "Dataset is not ready for preview")

    async with aiofiles.open(dataset.file_path, "rb") as f:
        content = await f.read()

    df = parse_file(content, dataset.original_filename)
    preview = df.head(rows).fillna("").to_dict(orient="records")

    return {
        "columns": list(df.columns),
        "rows": preview,
        "total_rows": len(df),
        "column_classification": classify_columns(dataset.columns_metadata),
        "forecast_candidates": find_time_series_candidates(dataset.columns_metadata),
        "date_column": find_date_column(dataset.columns_metadata),
    }
