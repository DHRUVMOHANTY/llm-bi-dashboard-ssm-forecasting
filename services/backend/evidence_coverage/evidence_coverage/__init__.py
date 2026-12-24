"""
Evidence Coverage Sprint — additive, side-channel evidence expansion.

Public API: :func:`build_evidence_coverage`. See ``engine.py`` for the full contract.
"""
from __future__ import annotations

from .engine import build_evidence_coverage
from .models import EvidenceCoverage, MetricEvidence

__all__ = ["build_evidence_coverage", "EvidenceCoverage", "MetricEvidence"]
