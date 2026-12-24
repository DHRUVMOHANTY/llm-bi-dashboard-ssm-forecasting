"""
Connector-backed forecasting (Phase 20.5, slice 3).

``forecast_semantic(config, measure, group_by=...)`` builds grain-aware time series
from the semantic runtime and projects them with the Mamba SSM — overall or per
segment — returning a cached :class:`ConnectorForecastResult`.
"""

from .engine import forecast_semantic
from .models import ConnectorForecastResult, ForecastSeries

__all__ = ["forecast_semantic", "ConnectorForecastResult", "ForecastSeries"]
