"""
Generates all PromptItems needed for DashboardSchema text fields.

Each function produces one PromptItem — one LLM call — covering exactly
one natural-language field in the target schema.

Structural fields (widget types, chart types, layout, computedData) are
built deterministically by the schema assembler (Step 3) — NOT by the LLM.
"""

from __future__ import annotations

from semantic_parser.models import SemanticMetadata, NarrativeSignal
from prompt_builder.models import PromptItem, PromptPackage, PromptTaskType, TOKEN_BUDGETS
from prompt_builder.context_builder import (
    build_full_context,
    build_kpi_context,
    build_narrative_context,
    build_time_series_context,
    build_forecast_context,
)
from prompt_builder.token_utils import estimate_tokens, truncate_to_budget

_ROLE = (
    "You are a senior business intelligence analyst writing for an executive dashboard. "
    "Be concise, professional, and data-driven."
)


# ── Dashboard title ────────────────────────────────────────────────────────────

def build_title_prompt(metadata: SemanticMetadata, user_intent: str | None = None) -> PromptItem:
    industry = metadata.industry_hint or "business"
    intent_line = f"Purpose: {user_intent}. " if user_intent else ""
    kpis = ", ".join(metadata.kpi_candidates[:3]) if metadata.kpi_candidates else "key metrics"
    ts = metadata.time_series
    period = f" for {ts.date_range_days // 365} years of data" if ts and ts.date_range_days >= 365 else ""

    prompt = (
        f"Write a professional business intelligence dashboard title for a {industry} dataset "
        f"tracking {kpis}{period}. {intent_line}"
        f"The title should be 5-8 words, no quotes. Title:"
    )
    return PromptItem(
        task_id="dashboard_title",
        task_type=PromptTaskType.TITLE,
        prompt=prompt,
        max_new_tokens=TOKEN_BUDGETS[PromptTaskType.TITLE],
        field_path="title",
        context_tokens_estimate=estimate_tokens(prompt),
    )


# ── Dashboard description ──────────────────────────────────────────────────────

def build_description_prompt(metadata: SemanticMetadata, user_intent: str | None = None) -> PromptItem:
    industry = metadata.industry_hint or "business"
    intent_line = f"Purpose: {user_intent}. " if user_intent else ""
    signals = build_narrative_context(metadata, max_signals=2)

    prompt = (
        f"Summarise this {industry} business dashboard in one sentence. "
        f"Key data signals: {signals}. {intent_line}"
        f"One-sentence professional summary:"
    )
    return PromptItem(
        task_id="dashboard_description",
        task_type=PromptTaskType.DESCRIPTION,
        prompt=prompt,
        max_new_tokens=TOKEN_BUDGETS[PromptTaskType.DESCRIPTION],
        field_path="description",
        context_tokens_estimate=estimate_tokens(prompt),
    )


# ── Section titles ─────────────────────────────────────────────────────────────

_SECTION_THEMES = [
    ("executive_summary",  "executive KPI overview section",              "Executive Summary"),
    ("sales_section",      "sales, revenue, and order analytics section", "Sales Analytics"),
    ("forecast_section",   "predictive forecasting section",              "Revenue Forecasting"),
]

def build_section_title_prompts(metadata: SemanticMetadata) -> list[PromptItem]:
    items: list[PromptItem] = []
    for section_id, description, fallback in _SECTION_THEMES:
        prompt = (
            f"{_ROLE}\n\n"
            f"Write a concise dashboard section header for: {description}.\n"
            f"Industry: {metadata.industry_hint or 'business'}.\n"
            f"Output only the section title (2-4 words, title case, no punctuation):"
        )
        items.append(PromptItem(
            task_id=f"section_title_{section_id}",
            task_type=PromptTaskType.SECTION_TITLE,
            prompt=prompt,
            max_new_tokens=TOKEN_BUDGETS[PromptTaskType.SECTION_TITLE],
            field_path=f"sections[{section_id}].title",
            context_tokens_estimate=estimate_tokens(prompt),
        ))
    return items


# ── Insight texts ──────────────────────────────────────────────────────────────

def build_insight_prompts(metadata: SemanticMetadata, count: int = 4) -> list[PromptItem]:
    items: list[PromptItem] = []
    for i, signal in enumerate(metadata.narrative_signals[:count]):
        severity_map = {
            "growth_leader": "positive",
            "top_performer": "positive",
            "correlation": "info",
            "decline_risk": "negative",
            "outlier_high": "warning",
            "outlier_low": "warning",
            "anomaly": "warning",
            "bottom_performer": "negative",
            "seasonal_peak": "info",
        }
        severity = severity_map.get(signal.signal_type.value, "info")

        prompt = (
            f"{_ROLE}\n\n"
            f"Data signal: {signal.description}\n"
            f"Industry: {metadata.industry_hint or 'business'}.\n"
            f"\nExpand this into one actionable business insight (2-3 sentences, "
            f"professional tone, explain the business implication, no bullet points):"
        )
        prompt = truncate_to_budget(prompt, 500)
        items.append(PromptItem(
            task_id=f"insight_{i}",
            task_type=PromptTaskType.INSIGHT_TEXT,
            prompt=prompt,
            max_new_tokens=TOKEN_BUDGETS[PromptTaskType.INSIGHT_TEXT],
            field_path=f"widgets[insight_{i}].text",
            context_tokens_estimate=estimate_tokens(prompt),
        ))
    return items


# ── Chart narrative summaries ──────────────────────────────────────────────────

def build_chart_summary_prompts(metadata: SemanticMetadata, count: int = 3) -> list[PromptItem]:
    items: list[PromptItem] = []
    for i, viz in enumerate(metadata.viz_recommendations[:count]):
        x = viz.x_column or "category"
        y = viz.y_column or "value"
        group = f" grouped by {viz.group_by}" if viz.group_by else ""
        ts_ctx = build_time_series_context(metadata) if viz.x_column == (metadata.time_series.date_column if metadata.time_series else None) else ""

        prompt = (
            f"{_ROLE}\n\n"
            f"Chart: {viz.chart_type.value} of {y} by {x}{group}.\n"
            f"{ts_ctx}\n"
            f"Context: {viz.reason}\n"
            f"\nWrite a one-sentence chart summary explaining the key business insight "
            f"from this visualization (professional, specific, no generic phrases):"
        )
        prompt = truncate_to_budget(prompt, 500)
        items.append(PromptItem(
            task_id=f"chart_summary_{i}",
            task_type=PromptTaskType.NARRATIVE_SUMMARY,
            prompt=prompt,
            max_new_tokens=TOKEN_BUDGETS[PromptTaskType.NARRATIVE_SUMMARY],
            field_path=f"widgets[chart_{i}].summary",
            context_tokens_estimate=estimate_tokens(prompt),
        ))
    return items


# ── Forecast commentary ────────────────────────────────────────────────────────

def build_forecast_commentary_prompt(metadata: SemanticMetadata) -> PromptItem | None:
    if not metadata.forecast_candidates:
        return None
    fc = metadata.forecast_candidates[0]
    ts_ctx = build_time_series_context(metadata)
    signal_ctx = build_narrative_context(metadata, max_signals=2)

    prompt = (
        f"{_ROLE}\n\n"
        f"Metric to forecast: {fc.column} ({fc.reason}).\n"
        f"Forecast horizon: {fc.suggested_horizon} steps ahead.\n"
        f"Time-series: {ts_ctx}\n"
        f"Recent trends:\n{signal_ctx}\n"
        f"\nWrite a 2-sentence forecast commentary explaining what the Mamba SSM model "
        f"predicts and what this means for the business:"
    )
    prompt = truncate_to_budget(prompt, 600)
    return PromptItem(
        task_id="forecast_commentary",
        task_type=PromptTaskType.FORECAST_COMMENTARY,
        prompt=prompt,
        max_new_tokens=TOKEN_BUDGETS[PromptTaskType.FORECAST_COMMENTARY],
        field_path="widgets[forecast_revenue].summary",
        context_tokens_estimate=estimate_tokens(prompt),
    )


# ── Full dashboard PromptPackage ───────────────────────────────────────────────

def build_dashboard_prompt_package(
    metadata: SemanticMetadata,
    user_intent: str | None = None,
    verbosity: str = "medium",
) -> PromptPackage:
    """Build the dashboard prompt set, sized + paced by the CognitionProfile.

    The profile controls insight/chart prompt counts (granularity) and the LLM
    token budget per field (technical depth / prose length).
    """
    # Deferred import: prompt_builder and schema_assembler are mutually dependent
    # at package-init time; importing cognition at call time avoids the cycle.
    from schema_assembler.cognition import get_profile, scale_tokens

    profile = get_profile(verbosity)
    package = PromptPackage(
        mode="dashboard",
        dataset_id=metadata.dataset_id,
        industry_hint=metadata.industry_hint,
    )

    package.add(build_title_prompt(metadata, user_intent))
    package.add(build_description_prompt(metadata, user_intent))

    for item in build_section_title_prompts(metadata):
        package.add(item)

    for item in build_insight_prompts(metadata, count=profile.insight_count):
        package.add(item)

    for item in build_chart_summary_prompts(metadata, count=profile.chart_count):
        package.add(item)

    fc_item = build_forecast_commentary_prompt(metadata)
    if fc_item:
        package.add(fc_item)

    # Technical-depth scaling: stretch/shrink each prose budget by the profile.
    for item in package.prompts:
        item.max_new_tokens = scale_tokens(item.max_new_tokens, profile)

    return package
