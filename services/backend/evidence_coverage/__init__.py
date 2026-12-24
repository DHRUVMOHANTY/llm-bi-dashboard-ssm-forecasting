"""
Evidence Coverage Sprint — additive, side-channel evidence expansion.

Public API: :func:`build_evidence_coverage`, :func:`promote_evidence` (RFC-003). See ``engine.py``
for the full contract.
"""
from __future__ import annotations

from .engine import build_evidence_coverage, promote_evidence
from .models import EvidenceCoverage, MetricEvidence

__all__ = ["build_evidence_coverage", "promote_evidence", "EvidenceCoverage", "MetricEvidence"]
