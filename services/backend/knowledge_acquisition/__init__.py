"""
Knowledge Acquisition Engine (Phase 50).

Turns raw enterprise artifacts (database schemas, CSV exports, SQL DDL, data dictionaries, an
already-built SemanticModel, …) into complete **draft** knowledge packs that a business analyst
reviews and approves — transforming enterprise onboarding from a software task into a knowledge-
review task. Deterministic and explainable; no AI, no OCR, no automatic publication.

It is a *producer* that sits alongside the Enterprise Knowledge Layer: it reads the EKL's resolver
and validator as knowledge sources, but never modifies the EKL, the parser, or runtime behaviour.

Typical use::

    from knowledge_acquisition import acquire, validate_draft, approve, publish
    res = acquire("sql_ddl", ddl_text, org="hpcl", business_unit="pipeline", root=staging)
    validate_draft(staging, "hpcl", "pipeline")     # must pass before approval
    approve(staging, "hpcl", "pipeline")            # explicit; never automatic
    publish(staging, "hpcl", "pipeline", live_root) # promote into the live tree
"""

from __future__ import annotations

from . import ingest
from .approval import (
    ApprovalResult, approve, publish, set_decisions, validate_draft)
from .diff import diff_pack
from .engine import AcquisitionResult, acquire, acquire_from_schema
from .ingest import (
    FUTURE_KINDS, IMPLEMENTED_KINDS, from_csv, from_data_dictionary, from_dict,
    from_semantic_model, from_sql_ddl)
from .models import (
    AnalyzedSchema, DiffReport, DraftPack, RawSchema, ReviewItem)
from .review import ReviewReport, build_review

__all__ = [
    # orchestration
    "acquire", "acquire_from_schema", "AcquisitionResult",
    # ingest
    "ingest", "from_dict", "from_csv", "from_sql_ddl", "from_data_dictionary",
    "from_semantic_model", "IMPLEMENTED_KINDS", "FUTURE_KINDS",
    # review / approval / diff
    "build_review", "ReviewReport", "ReviewItem",
    "validate_draft", "approve", "publish", "set_decisions", "ApprovalResult",
    "diff_pack", "DiffReport",
    # contracts
    "RawSchema", "AnalyzedSchema", "DraftPack",
]
