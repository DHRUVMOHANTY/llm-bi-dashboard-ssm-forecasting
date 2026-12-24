"""
Phase 29B.2 — Risk Engine.

Evidence-backed risks to future performance, derived only from observed intelligence
(Figure Registry, Driver Engine, Forecast + ForecastConfidence, ranking, polarity). Never
generic, never fabricated; "no material risks" is a valid answer.
"""
from .engine import build_risks, risks_from_bundle
from .models import Risk

__all__ = ["Risk", "build_risks", "risks_from_bundle"]
