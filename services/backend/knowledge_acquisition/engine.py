"""
Acquisition orchestrator (Phase 50, Part 10 — enterprise readiness).

``acquire(...)`` runs the full pipeline end-to-end:

    artifact ─▶ ingest ─▶ analyze ─▶ extract (concepts/KPIs via EKL) ─▶ relationships ─▶ draft pack

for ANY organisation, from artifacts alone — onboarding HPCL / Shell / Reliance / BPCL becomes a
matter of supplying their schemas, not writing code. The output is always a ``status=draft`` pack
requiring business review; nothing is published.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import analyzer, draft as draft_mod, extract as extract_mod, ingest as ingest_mod
from . import relationships as rel_mod
from .models import AnalyzedSchema, DraftPack, RawSchema
from .relationships import structural_relationships
from .review import ReviewReport, build_review


@dataclass
class AcquisitionResult:
    draft: DraftPack
    analyzed: AnalyzedSchema
    review: ReviewReport
    written_to: str | None = None

    def to_dict(self) -> dict:
        return {"draft": self.draft.to_summary(), "review": self.review.summary,
                "writtenTo": self.written_to}


def acquire(kind: str, artifact, *, org: str, business_unit: str,
            resolve_org: str = "generic", root: str | Path | None = None,
            **ingest_kwargs) -> AcquisitionResult:
    """Acquire a draft pack from an enterprise artifact. If ``root`` is given, the draft is written
    to that staging tree (9 files + ``_review.json``); otherwise it is returned in memory only."""
    raw: RawSchema = ingest_mod.ingest(kind, artifact, **ingest_kwargs)
    analyzed = analyzer.analyze(raw)
    extraction = extract_mod.extract(analyzed, org=resolve_org)
    rels = rel_mod.discover(analyzed, extraction)
    pack = draft_mod.build_pack(org, business_unit, analyzed, extraction, rels)
    structural = structural_relationships(rels)
    review = build_review(pack, structural=structural)

    written_to = None
    if root is not None:
        bu_dir = draft_mod.write_pack(pack, root, structural=structural)
        written_to = str(bu_dir)

    return AcquisitionResult(draft=pack, analyzed=analyzed, review=review, written_to=written_to)


def acquire_from_schema(raw: RawSchema, *, org: str, business_unit: str,
                        resolve_org: str = "generic",
                        root: str | Path | None = None) -> AcquisitionResult:
    """Same pipeline when a :class:`RawSchema` is already in hand (skips the adapter step)."""
    analyzed = analyzer.analyze(raw)
    extraction = extract_mod.extract(analyzed, org=resolve_org)
    rels = rel_mod.discover(analyzed, extraction)
    pack = draft_mod.build_pack(org, business_unit, analyzed, extraction, rels)
    structural = structural_relationships(rels)
    review = build_review(pack, structural=structural)
    written_to = None
    if root is not None:
        written_to = str(draft_mod.write_pack(pack, root, structural=structural))
    return AcquisitionResult(draft=pack, analyzed=analyzed, review=review, written_to=written_to)
