import logging
from contextlib import asynccontextmanager

import torch
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from inference.analyzer import analyze_dataset, generate_text
from model.loader import get_model, get_model_info

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load and warm up the model at startup so the first request isn't slow.
    # flan-t5-xl download (~6 GB) happens here on first-ever cold start.
    logger.info("Starting model load on startup ...")
    try:
        get_model()
        info = get_model_info()
        logger.info(
            f"Model ready: {info['model_name']} | "
            f"quant={info['quantization']} | device={info['device']} | "
            f"VRAM={info['vram_allocated_gb']} GB"
        )
    except Exception as e:
        logger.error(f"Model load failed at startup: {e}")
    yield


app = FastAPI(
    title="AI BI Platform — Transformer",
    version="0.5.0",
    lifespan=lifespan,
)


class AnalyzeRequest(BaseModel):
    dataset_sample: list[dict]
    prompt: str
    analysis_type: str = "general"


class GenerateTextRequest(BaseModel):
    """Structured single-prompt text generation — used by the prompt builder pipeline."""
    task_id: str
    prompt: str
    max_new_tokens: int = 80
    task_type: str = "general"


@app.get("/health")
async def health():
    cuda_available = torch.cuda.is_available()
    info = get_model_info()
    return {
        "status": "healthy",
        "service": "transformer",
        "model": info["model_name"],
        "model_loaded": info["loaded"],
        "quantization": info["quantization"],
        "device": info["device"],
        "cuda_available": cuda_available,
        "cuda_device": torch.cuda.get_device_name(0) if cuda_available else None,
        "cuda_version": torch.version.cuda,
        "torch_version": torch.__version__,
        "vram_allocated_gb": info["vram_allocated_gb"],
        "vram_reserved_gb": info["vram_reserved_gb"],
    }


@app.post("/analyze")
async def analyze(req: AnalyzeRequest):
    if not req.prompt.strip():
        raise HTTPException(400, "prompt cannot be empty")
    result = analyze_dataset(
        dataset_sample=req.dataset_sample,
        prompt=req.prompt,
        analysis_type=req.analysis_type,
    )
    return result


@app.post("/generate/text")
async def generate_text_endpoint(req: GenerateTextRequest):
    if not req.prompt.strip():
        raise HTTPException(400, "prompt cannot be empty")
    if not (1 <= req.max_new_tokens <= 256):
        raise HTTPException(400, "max_new_tokens must be 1–256")
    result = generate_text(prompt=req.prompt, max_new_tokens=req.max_new_tokens)
    return {
        "task_id": req.task_id,
        "task_type": req.task_type,
        "text": result["text"],
        "model": result["model"],
        "device": result["device"],
        "input_tokens": result["input_tokens"],
        "output_tokens": result["output_tokens"],
    }
