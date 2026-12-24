import torch
import torch.nn as nn

try:
    from mamba_ssm import Mamba
    MAMBA_AVAILABLE = True
except ImportError:
    MAMBA_AVAILABLE = False


class _MambaBlock(nn.Module):
    def __init__(self, d_model: int):
        super().__init__()
        if MAMBA_AVAILABLE:
            self.ssm = Mamba(d_model=d_model, d_state=16, d_conv=4, expand=2)
        else:
            # GRU fallback if mamba-ssm import fails at runtime
            self.ssm = nn.GRU(d_model, d_model, batch_first=True)
        self.norm = nn.LayerNorm(d_model)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if MAMBA_AVAILABLE:
            return self.norm(x + self.ssm(x))
        out, _ = self.ssm(x)
        return self.norm(x + out)


class MambaForecaster(nn.Module):
    """
    Lightweight Mamba SSM sequence model for univariate time series forecasting.
    Trained from scratch per-request on the uploaded dataset.
    Architecture: linear projection → N Mamba blocks → linear output head.
    """

    def __init__(self, d_model: int = 64, n_layers: int = 3, horizon: int = 12):
        super().__init__()
        self.horizon = horizon
        self.input_proj = nn.Linear(1, d_model)
        self.blocks = nn.ModuleList([_MambaBlock(d_model) for _ in range(n_layers)])
        self.output_proj = nn.Linear(d_model, horizon)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: (batch, seq_len) — z-normalised values
        h = self.input_proj(x.unsqueeze(-1))   # (batch, seq_len, d_model)
        for block in self.blocks:
            h = block(h)
        return self.output_proj(h[:, -1, :])   # (batch, horizon)
