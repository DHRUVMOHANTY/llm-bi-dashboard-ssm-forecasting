from __future__ import annotations

import random

import numpy as np
import torch
import torch.nn as nn

from model.mamba_forecaster import MAMBA_AVAILABLE, MambaForecaster

_WINDOW = 32      # context window fed into the model
_TRAIN_STEPS = 150
_D_MODEL = 64
_N_LAYERS = 3
# Phase 30: a fixed seed makes every forecast DETERMINISTIC — the same series always trains the
# same model to the same weights and returns the same curve. Without this, each call re-trains
# from a random init, so the dashboard and presentation could show different curves for one
# metric. Reproducibility is the whole point of "one forecast per metric".
_SEED = 1337


def _seed_everything(seed: int = _SEED) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def fit_and_forecast(
    time_series: list[float],
    horizon: int,
    device: str = "cuda",
) -> dict:
    _seed_everything()      # deterministic weights + training trajectory for this input
    series = np.array(time_series, dtype=np.float32)

    if len(series) < max(horizon * 2, 10):
        return _statistical_fallback(time_series, horizon)

    # Z-normalise
    mu, sigma = float(series.mean()), float(series.std()) + 1e-8
    norm = (series - mu) / sigma

    window = min(_WINDOW, len(norm) // 2)
    if window < 4:
        return _statistical_fallback(time_series, horizon)

    # Sliding-window dataset
    X, y = [], []
    for i in range(len(norm) - window - horizon + 1):
        X.append(norm[i : i + window])
        y.append(norm[i + window : i + window + horizon])

    if not X:
        return _statistical_fallback(time_series, horizon)

    X_t = torch.tensor(X, dtype=torch.float32, device=device)
    y_t = torch.tensor(y, dtype=torch.float32, device=device)

    model = MambaForecaster(d_model=_D_MODEL, n_layers=_N_LAYERS, horizon=horizon).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=_TRAIN_STEPS)

    model.train()
    final_loss = 0.0
    for _ in range(_TRAIN_STEPS):
        pred = model(X_t)
        loss = nn.functional.mse_loss(pred, y_t)
        opt.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        scheduler.step()
        final_loss = loss.item()

    model.eval()
    with torch.no_grad():
        ctx = torch.tensor(
            norm[-window:], dtype=torch.float32, device=device
        ).unsqueeze(0)
        forecast_norm = model(ctx).squeeze(0).cpu().numpy()

    forecast = forecast_norm * sigma + mu

    # Residual std on training set as proxy for uncertainty
    with torch.no_grad():
        train_pred = model(X_t).cpu().numpy()
    residual_std = float(np.std((train_pred - y_t.cpu().numpy()) * sigma))

    return {
        "model": "mamba" if MAMBA_AVAILABLE else "gru_fallback",
        "forecast": forecast.tolist(),
        "confidence_lower": (forecast - residual_std).tolist(),
        "confidence_upper": (forecast + residual_std).tolist(),
        "input_length": len(time_series),
        "horizon": horizon,
        "train_loss": round(final_loss, 6),
        "mamba_available": MAMBA_AVAILABLE,
    }


_FALLBACK_ALPHA = 0.5   # level smoothing
_FALLBACK_BETA = 0.3    # trend smoothing
_FALLBACK_PHI = 0.90    # trend damping — standard damped-trend value (Gardner & McKenzie)


def _statistical_fallback(series: list[float], horizon: int) -> dict:
    """Holt's damped-trend exponential smoothing when the series is too short for the SSM
    (most real datasets in this platform: 12-24 months of monthly history against a
    12-step horizon never clears ``fit_and_forecast``'s ``horizon * 2`` minimum, so THIS
    is the forecast most metrics actually get).

    Replaces a prior naive trend estimate — ``(arr[-1] - arr[0]) / (n - 1)`` — that used
    only the series' first and last point. Two problems, found live on real HR data: (1) a
    single noisy endpoint can swing the ENTIRE multi-year projection, since none of the
    points in between are consulted; (2) the resulting trend was extrapolated in an
    undamped straight line forever, which is implausible for any real business metric over
    a long horizon (an ever-declining Payroll Cost eventually crosses zero). Holt's damped
    trend is the standard fix for both: ``level``/``trend`` are updated recursively from
    EVERY point (smoothing out a single outlier's influence), and the damping factor
    ``phi < 1`` makes the trend's contribution shrink geometrically with each future step —
    the forecast genuinely levels off (plateaus) toward a stable value at a long horizon,
    rather than running away in a straight line. A plateau from THIS mechanism is a
    deliberate, textbook-correct forecasting behavior; a "plateau" that was actually a
    noise-cancelled near-zero trend from the old two-point estimate was not.
    """
    arr = np.array(series, dtype=np.float64)
    n = len(arr)
    level = arr[0]
    trend = float(arr[1] - arr[0]) if n > 1 else 0.0
    for t in range(1, n):
        prev_level = level
        level = _FALLBACK_ALPHA * arr[t] + (1 - _FALLBACK_ALPHA) * (prev_level + _FALLBACK_PHI * trend)
        trend = _FALLBACK_BETA * (level - prev_level) + (1 - _FALLBACK_BETA) * _FALLBACK_PHI * trend

    forecast: list[float] = []
    damped_sum = 0.0
    phi_pow = _FALLBACK_PHI
    for _ in range(horizon):
        damped_sum += phi_pow
        forecast.append(float(level + trend * damped_sum))
        phi_pow *= _FALLBACK_PHI

    std = float(np.std(arr)) if len(arr) > 1 else abs(level) * 0.1 + 1e-6
    return {
        "model": "damped_trend_fallback",
        "forecast": forecast,
        "confidence_lower": [v - std for v in forecast],
        "confidence_upper": [v + std for v in forecast],
        "input_length": len(series),
        "horizon": horizon,
        "train_loss": None,
        "mamba_available": MAMBA_AVAILABLE,
    }
