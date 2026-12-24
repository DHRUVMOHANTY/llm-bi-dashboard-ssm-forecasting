"""
Internal typed contracts for the schema assembler pipeline.

These dataclasses are used during assembly only — the final output is a plain
dict that matches the TypeScript DashboardSchema / PresentationSchema contracts
and can be serialised directly to JSON.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel


# ── Widget computed-data shapes ────────────────────────────────────────────────

@dataclass
class KpiComputedData:
    value: float
    previousValue: float | None = None
    change: float | None = None
    changePercent: float | None = None
    sparkline: list[float] | None = None

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"value": round(self.value, 2)}
        if self.previousValue is not None:
            d["previousValue"] = round(self.previousValue, 2)
        if self.change is not None:
            d["change"] = round(self.change, 2)
        if self.changePercent is not None:
            d["changePercent"] = round(self.changePercent, 1)
        if self.sparkline:
            d["sparkline"] = [round(v, 2) for v in self.sparkline]
        return d


@dataclass
class ChartComputedData:
    categories: list[str] | None = None
    series: list[dict[str, Any]] | None = None   # [{name, data}]
    items: list[dict[str, Any]] | None = None    # [{name, value}] for pie/donut

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {}
        if self.categories:
            d["categories"] = self.categories
        if self.series:
            d["series"] = self.series
        if self.items:
            d["items"] = self.items
        return d


@dataclass
class ForecastComputedData:
    historical: list[float] = field(default_factory=list)
    forecast: list[float] = field(default_factory=list)
    lower: list[float] = field(default_factory=list)
    upper: list[float] = field(default_factory=list)
    anomalies: list[float] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "historical": [round(v, 2) for v in self.historical],
            "forecast": [round(v, 2) for v in self.forecast],
            "lower": [round(v, 2) for v in self.lower],
            "upper": [round(v, 2) for v in self.upper],
            "anomalies": self.anomalies,
            "labels": self.labels,
        }


@dataclass
class TableComputedData:
    rows: list[dict[str, Any]] = field(default_factory=list)
    total: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {"rows": self.rows, "total": self.total}


# ── Pipeline output models ─────────────────────────────────────────────────────

class GenerationStats(BaseModel):
    prompts_fired: int = 0
    prompts_succeeded: int = 0
    prompts_failed: int = 0
    transformer_available: bool = True
    fallback_used: bool = False
    generation_time_s: float = 0.0


class GeneratedDashboardResponse(BaseModel):
    dashboardId: str
    dataset_id: str
    generated_at: str
    schema: dict[str, Any]
    stats: GenerationStats


class GeneratedPresentationResponse(BaseModel):
    presentationId: str
    dataset_id: str
    generated_at: str
    schema: dict[str, Any]
    stats: GenerationStats
