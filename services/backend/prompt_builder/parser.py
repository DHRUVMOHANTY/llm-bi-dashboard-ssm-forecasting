"""
Main prompt builder orchestrator.

Entry points:
  build_prompts(metadata, mode, user_intent, verbosity) → PromptPackage

The PromptPackage is handed to the transformer client in Phase 9c Step 3.
Each PromptItem in the package maps to one /generate/text call.
"""

from __future__ import annotations

from semantic_parser.models import SemanticMetadata
from prompt_builder.models import PromptPackage
from prompt_builder.dashboard_prompts import build_dashboard_prompt_package
from prompt_builder.presentation_prompts import build_presentation_prompt_package


def build_prompts(
    metadata: SemanticMetadata,
    mode: str = "dashboard",
    user_intent: str | None = None,
    verbosity: str = "medium",
) -> PromptPackage:
    """
    Build the full PromptPackage for a schema generation run.

    Args:
        metadata:     Output of run_semantic_parse() — the cognition bridge.
        mode:         "dashboard" or "presentation".
        user_intent:  Optional free-text description of what the user wants
                      (e.g. "executive sales review for Q4 board meeting").
        verbosity:    "minimal" | "medium" | "detailed" — controls how many
                      LLM calls are made and how much narrative is generated.

    Returns:
        PromptPackage — a serialisable collection of ready-to-fire prompts.
        Each item has task_id, prompt string, max_new_tokens, and field_path
        so the schema assembler can slot results directly into the schema.
    """
    if mode == "presentation":
        return build_presentation_prompt_package(
            metadata=metadata,
            user_intent=user_intent,
            verbosity=verbosity,
        )
    return build_dashboard_prompt_package(
        metadata=metadata,
        user_intent=user_intent,
        verbosity=verbosity,
    )
