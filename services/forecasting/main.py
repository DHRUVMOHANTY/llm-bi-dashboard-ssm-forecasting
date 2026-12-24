import torch
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from inference.forecaster import fit_and_forecast

app = FastAPI(title="AI BI Platform — Forecasting", version="0.3.0")

_DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


class ForecastRequest(BaseModel):
    model_config = {"protected_namespaces": ()}

    time_series: list[float]
    horizon: int = 12
    target_column: str = "value"
    model_type: str = "mamba"


@app.get("/health")
async def health():
    cuda_available = torch.cuda.is_available()
    try:
        from mamba_ssm import Mamba  # noqa: F401
        mamba_installed = True
    except ImportError:
        mamba_installed = False
    return {
        "status": "healthy",
        "service": "forecasting",
        "cuda_available": cuda_available,
        "cuda_device": torch.cuda.get_device_name(0) if cuda_available else None,
        "cuda_version": torch.version.cuda,
        "torch_version": torch.__version__,
        "mamba_installed": mamba_installed,
        "inference_device": _DEVICE,
    }


@app.post("/forecast")
async def forecast(req: ForecastRequest):
    if len(req.time_series) < 4:
        raise HTTPException(400, "time_series must have at least 4 values")
    if not (1 <= req.horizon <= 365):
        raise HTTPException(400, "horizon must be between 1 and 365")

    result = fit_and_forecast(
        time_series=req.time_series,
        horizon=req.horizon,
        device=_DEVICE,
    )
    result["target_column"] = req.target_column
    return result
