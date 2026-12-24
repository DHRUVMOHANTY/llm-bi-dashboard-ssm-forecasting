"""
Enterprise Knowledge Evaluation Framework (Phase 49).

Turns the EKL from infrastructure into *measurable* business intelligence. Every function here is
deterministic, offline and read-only — it **evaluates** knowledge, it never modifies it (no change
to the parser, retrieval, embeddings or the authoring framework). No AI, no telemetry.

  • :mod:`coverage`  — per-pack authoring-completeness coverage engine (Part 1)
  • :mod:`quality`   — deterministic knowledge quality scoring (Part 2)
  • :mod:`benchmark` — industry benchmarks comparing the legacy parser vs the EKL-enhanced parser (Part 3)
  • :mod:`gaps`      — knowledge-gap report + where-to-author-next recommendations (Part 4)
  • :mod:`dashboard` — developer-only diagnostics aggregating all of the above (Part 7)

This subpackage is intentionally NOT imported by ``enterprise_knowledge.__init__`` (it pulls in
the semantic parser for benchmarking); import it explicitly: ``from enterprise_knowledge.evaluation
import knowledge_dashboard``.
"""

from __future__ import annotations

from .coverage import CoverageReport, coverage_for, coverage_for_all
from .dashboard import KnowledgeDashboard, knowledge_dashboard, render_dashboard
from .gaps import GapReport, gaps_for, gaps_for_all
from .quality import QualityReport, quality_for, quality_for_all

__all__ = [
    "CoverageReport", "coverage_for", "coverage_for_all",
    "QualityReport", "quality_for", "quality_for_all",
    "GapReport", "gaps_for", "gaps_for_all",
    "KnowledgeDashboard", "knowledge_dashboard", "render_dashboard",
]
