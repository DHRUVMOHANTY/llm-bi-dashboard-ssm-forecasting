"""
Typed contracts for the prompt builder output.

PromptPackage is the serialisable hand-off between:
  prompt_builder  →  transformer inference  →  schema assembler (Step 3)

Design principle:
  One PromptItem = one LLM call = one natural-language field in the final schema.
  Structural fields (widget types, layouts, chart types) are built deterministically
  by the schema assembler — the LLM only fills in language.
"""

from __future__ import annotations
from enum import Enum
from pydantic import BaseModel, Field


class PromptTaskType(str, Enum):
    TITLE = "title"                        # dashboard or presentation title
    DESCRIPTION = "description"            # one-sentence dataset/dashboard description
    SECTION_TITLE = "section_title"        # section header label
    INSIGHT_TEXT = "insight_text"          # single insight card body text
    NARRATIVE_SUMMARY = "narrative_summary"  # chart or slide summary paragraph
    RECOMMENDATION = "recommendation"      # strategic recommendation text
    FORECAST_COMMENTARY = "forecast_commentary"  # forecast slide summary


class PromptItem(BaseModel):
    """A single ready-to-fire LLM prompt with declared budget."""
    task_id: str                            # unique key e.g. "dashboard_title", "insight_0"
    task_type: PromptTaskType
    prompt: str                             # full prompt string to send to transformer
    max_new_tokens: int                     # declared output token budget
    field_path: str                         # dot-path into the target schema e.g. "title", "widgets[2].text"
    context_tokens_estimate: int = 0        # approximate input token count


class PromptPackage(BaseModel):
    """
    Complete set of LLM prompts for one schema generation run.
    The schema assembler fires these in order and slots results into the schema.
    """
    mode: str                              # "dashboard" or "presentation"
    dataset_id: str | None = None
    industry_hint: str | None = None
    total_prompts: int = 0
    estimated_total_input_tokens: int = 0
    estimated_total_output_tokens: int = 0

    prompts: list[PromptItem] = Field(default_factory=list)

    def add(self, item: PromptItem) -> None:
        self.prompts.append(item)
        self.total_prompts = len(self.prompts)
        self.estimated_total_input_tokens += item.context_tokens_estimate
        self.estimated_total_output_tokens += item.max_new_tokens


# ── Token budgets per task type ────────────────────────────────────────────────
# flan-t5-base max output = 256. Keep each call well under that.

TOKEN_BUDGETS: dict[PromptTaskType, int] = {
    PromptTaskType.TITLE: 16,
    PromptTaskType.DESCRIPTION: 40,
    PromptTaskType.SECTION_TITLE: 12,
    PromptTaskType.INSIGHT_TEXT: 64,
    PromptTaskType.NARRATIVE_SUMMARY: 80,
    PromptTaskType.RECOMMENDATION: 80,
    PromptTaskType.FORECAST_COMMENTARY: 80,
}
