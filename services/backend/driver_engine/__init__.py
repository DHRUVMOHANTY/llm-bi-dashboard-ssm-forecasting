"""
Phase 29B.1 — Driver Engine.

Causal contribution-to-change analysis: which dimension values and which price/volume effects
CAUSED a strategic metric's change. Produces `bundle.drivers`; consumers come in later phases.

Exports:
  Driver                  — one causal contributor to change (model).
  build_drivers           — runtime orchestration: lead metric → dimension + PVM drivers.
  decompose_by_dimension  — pure: Δ per dimension value → growth/decline/concentration drivers.
  pvm_decompose           — pure: split Δ into volume vs rate effect.
"""
from .engine import build_drivers, decompose_by_dimension, pvm_decompose
from .models import Driver

__all__ = ["Driver", "build_drivers", "decompose_by_dimension", "pvm_decompose"]
