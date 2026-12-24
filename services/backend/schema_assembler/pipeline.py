"""
Staged async generation pipeline.

Stages per run:
  1. Semantic parse  — run_semantic_parse(df, columns_metadata)
  2. Schema skeleton — build deterministic structure + computed widget data
  3. Transformer check — health_check() to decide whether to fire prompts
  4. Prompt build    — build_prompts(metadata, mode, verbosity)
  5. LLM inference   — sequential generate_text() calls, per-item try/except
  6. Text slot-in    — overwrite natural-language fields with cleaned LLM output
  7. Repair          — repair_dashboard() / repair_presentation() for any gaps

Both generate_* functions always return a valid schema.
Transformer failure degrades gracefully to deterministic fallback text only.
"""
from __future__ import annotations

import logging
import time
from typing import Any

import pandas as pd

from orchestration.transformer_client import generate_text, health_check
from prompt_builder.parser import build_prompts
from schema_assembler.dashboard_builder import build_dashboard_skeleton, slot_dashboard_text
from schema_assembler.models import GenerationStats
from schema_assembler.presentation_builder import (
    build_presentation_skeleton,
    slot_presentation_text,
)
from schema_assembler.text_cleaner import clean_generated_text
from schema_assembler.validator import repair_dashboard, repair_presentation
from semantic_parser.parser import run_semantic_parse

logger = logging.getLogger(__name__)


# ── Internal prompt runner ─────────────────────────────────────────────────────

async def _fire_prompts(package, stats: GenerationStats) -> dict[str, str]:
    """
    Fire each PromptItem through the transformer sequentially.
    Captures failures per-item; the pipeline continues regardless.

    Returns dict of task_id → cleaned text for successful calls.
    """
    results: dict[str, str] = {}

    for item in package.prompts:
        stats.prompts_fired += 1
        try:
            response = await generate_text(
                task_id=item.task_id,
                prompt=item.prompt,
                max_new_tokens=item.max_new_tokens,
                task_type=item.task_type.value,
            )
            raw = response.get("text", "")
            cleaned = clean_generated_text(raw, item.task_type)
            if cleaned:
                results[item.task_id] = cleaned
                stats.prompts_succeeded += 1
                logger.debug("LLM OK  [%s]: %r", item.task_id, cleaned[:60])
            else:
                logger.debug("LLM empty/unusable [%s] — using fallback", item.task_id)
                stats.prompts_failed += 1
                stats.fallback_used = True
        except Exception as exc:
            logger.warning(
                "Transformer call failed [%s]: %s: %s",
                item.task_id, type(exc).__name__, exc,
            )
            stats.prompts_failed += 1
            stats.fallback_used = True

    return results


# ── Dashboard pipeline ─────────────────────────────────────────────────────────

async def generate_dashboard_from_df(
    df: pd.DataFrame,
    columns_metadata: list[dict],
    dataset_id: str,
    user_intent: str | None = None,
    verbosity: str = "medium",
    theme: str | None = None,
    focus_columns: list[str] | None = None,
) -> tuple[dict[str, Any], GenerationStats]:
    """
    Full dashboard generation pipeline.

    Always returns (schema, stats) — transformer failures cause stats.fallback_used=True
    but never raise an exception or return an incomplete schema.
    focus_columns (Communication Studio) leads the KPI/chart selection with the prompt's focus.
    """
    t0 = time.monotonic()
    stats = GenerationStats()

    # 1. Semantic parse
    metadata = run_semantic_parse(df, columns_metadata, dataset_id=dataset_id)

    # 2. Build deterministic skeleton with all computed widget data
    schema = build_dashboard_skeleton(
        df, metadata, dataset_id, theme=theme, verbosity=verbosity, focus_columns=focus_columns
    )

    # 3. Transformer availability check
    try:
        await health_check()
        stats.transformer_available = True
    except Exception as exc:
        logger.warning("Transformer unreachable — using fallback text: %s", exc)
        stats.transformer_available = False
        stats.fallback_used = True

    # 4-6. Build prompts → fire LLM → slot results
    if stats.transformer_available:
        package = build_prompts(
            metadata=metadata,
            mode="dashboard",
            user_intent=user_intent,
            verbosity=verbosity,
        )
        results = await _fire_prompts(package, stats)
        slot_dashboard_text(schema, results, metadata)

    # 7. Validate + repair
    repair_dashboard(schema, metadata)

    stats.generation_time_s = round(time.monotonic() - t0, 2)
    logger.info(
        "Dashboard generated: %d/%d prompts succeeded, %.1fs total (fallback=%s)",
        stats.prompts_succeeded, stats.prompts_fired,
        stats.generation_time_s, stats.fallback_used,
    )
    return schema, stats


# ── Presentation pipeline ──────────────────────────────────────────────────────

async def generate_presentation_from_df(
    df: pd.DataFrame,
    columns_metadata: list[dict],
    dataset_id: str,
    user_intent: str | None = None,
    verbosity: str = "medium",
    theme: str | None = None,
    archetype_override: str | None = None,
) -> tuple[dict[str, Any], GenerationStats]:
    """
    Full presentation generation pipeline.

    Always returns (schema, stats) — same graceful degradation as the dashboard pipeline.
    archetype_override (Communication Studio) forces the narrative story when supplied.
    """
    t0 = time.monotonic()
    stats = GenerationStats()

    metadata = run_semantic_parse(df, columns_metadata, dataset_id=dataset_id)

    schema = build_presentation_skeleton(
        df, metadata, dataset_id, verbosity=verbosity, theme=theme,
        archetype_override=archetype_override,
    )

    try:
        await health_check()
        stats.transformer_available = True
    except Exception as exc:
        logger.warning("Transformer unreachable — using fallback text: %s", exc)
        stats.transformer_available = False
        stats.fallback_used = True

    if stats.transformer_available:
        package = build_prompts(
            metadata=metadata,
            mode="presentation",
            user_intent=user_intent,
            verbosity=verbosity,
        )
        results = await _fire_prompts(package, stats)
        slot_presentation_text(schema, results, metadata)

    repair_presentation(schema, metadata)

    stats.generation_time_s = round(time.monotonic() - t0, 2)
    logger.info(
        "Presentation generated: %d/%d prompts succeeded, %.1fs total (fallback=%s)",
        stats.prompts_succeeded, stats.prompts_fired,
        stats.generation_time_s, stats.fallback_used,
    )
    return schema, stats
