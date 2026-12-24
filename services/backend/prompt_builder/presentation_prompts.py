"""
Generates all PromptItems needed for PresentationSchema text fields.

Slide structure (type, order, theme, layout) is built deterministically.
The LLM generates: slide titles, narrative bodies, KPI summaries, recommendations.

Verbosity modes:
  minimal  → title + 1 hero slide + KPI slide
  medium   → + chart slides + insight slide + forecast slide
  detailed → + narrative slides + recommendation slides + speaker notes
"""

from __future__ import annotations

from semantic_parser.models import SemanticMetadata
from prompt_builder.models import PromptItem, PromptPackage, PromptTaskType, TOKEN_BUDGETS
from prompt_builder.context_builder import (
    build_kpi_context,
    build_narrative_context,
    build_forecast_context,
    build_time_series_context,
)
from prompt_builder.token_utils import estimate_tokens, truncate_to_budget

_ROLE = (
    "You are a senior strategy consultant writing executive presentation content. "
    "Be concise, compelling, and data-driven."
)

VerbosityMode = str  # "minimal" | "medium" | "detailed"


# ── Presentation title ─────────────────────────────────────────────────────────

def build_pres_title_prompt(
    metadata: SemanticMetadata,
    user_intent: str | None = None,
) -> PromptItem:
    industry = metadata.industry_hint or "business"
    kpis = ", ".join(metadata.kpi_candidates[:2]) if metadata.kpi_candidates else "performance metrics"
    intent_line = f"Purpose: {user_intent}. " if user_intent else ""

    prompt = (
        f"{_ROLE}\n\n"
        f"Industry: {industry}. Key metrics: {kpis}.\n"
        f"{intent_line}"
        f"\nGenerate a compelling executive presentation title "
        f"(6-9 words, no quotes, no trailing punctuation):"
    )
    return PromptItem(
        task_id="presentation_title",
        task_type=PromptTaskType.TITLE,
        prompt=prompt,
        max_new_tokens=TOKEN_BUDGETS[PromptTaskType.TITLE],
        field_path="title",
        context_tokens_estimate=estimate_tokens(prompt),
    )


# ── Presentation subtitle ──────────────────────────────────────────────────────

def build_pres_subtitle_prompt(metadata: SemanticMetadata) -> PromptItem:
    industry = metadata.industry_hint or "business"
    ts = metadata.time_series
    period = f"for {ts.date_range_days // 365}-year dataset" if ts and ts.date_range_days >= 365 else ""

    prompt = (
        f"{_ROLE}\n\n"
        f"Industry: {industry}. {period}\n"
        f"\nWrite a one-line executive presentation subtitle "
        f"(max 12 words, professional, e.g. 'AI-Generated Business Intelligence Report'):"
    )
    return PromptItem(
        task_id="presentation_subtitle",
        task_type=PromptTaskType.DESCRIPTION,
        prompt=prompt,
        max_new_tokens=TOKEN_BUDGETS[PromptTaskType.DESCRIPTION],
        field_path="subtitle",
        context_tokens_estimate=estimate_tokens(prompt),
    )


# ── Hero slide narrative ───────────────────────────────────────────────────────

def build_hero_narrative_prompt(
    metadata: SemanticMetadata,
    user_intent: str | None = None,
) -> PromptItem:
    industry = metadata.industry_hint or "business"
    kpis = ", ".join(metadata.kpi_candidates[:3]) if metadata.kpi_candidates else "performance metrics"
    ts = metadata.time_series
    period = f"{ts.date_range_days // 30}-month" if ts and ts.date_range_days else "full-period"
    intent_line = f"Focus: {user_intent}. " if user_intent else ""

    prompt = (
        f"{_ROLE}\n\n"
        f"Industry: {industry}. {period} {industry} dataset. Key metrics: {kpis}.\n"
        f"{intent_line}"
        f"\nWrite a 2-sentence executive opening statement for a board-level presentation. "
        f"Sentence 1: strategic context. Sentence 2: what the data reveals. "
        f"No generic filler, no column names with underscores, professional tone:"
    )
    prompt = truncate_to_budget(prompt, 500)
    return PromptItem(
        task_id="hero_narrative",
        task_type=PromptTaskType.NARRATIVE_SUMMARY,
        prompt=prompt,
        max_new_tokens=TOKEN_BUDGETS[PromptTaskType.NARRATIVE_SUMMARY],
        field_path="slides[hero].description",
        context_tokens_estimate=estimate_tokens(prompt),
    )


# ── KPI slide summary ─────────────────────────────────────────────────────────

def build_kpi_slide_summary_prompt(metadata: SemanticMetadata) -> PromptItem:
    kpi_ctx = build_kpi_context(metadata)
    signals = build_narrative_context(metadata, max_signals=2, offset=1)

    prompt = (
        f"{_ROLE}\n\n"
        f"{kpi_ctx}\n"
        f"Trends:\n{signals}\n"
        f"\nWrite a one-sentence KPI summary for an executive audience "
        f"(highlight the strongest positive and one area of concern, professional tone):"
    )
    prompt = truncate_to_budget(prompt, 500)
    return PromptItem(
        task_id="kpi_slide_summary",
        task_type=PromptTaskType.NARRATIVE_SUMMARY,
        prompt=prompt,
        max_new_tokens=TOKEN_BUDGETS[PromptTaskType.NARRATIVE_SUMMARY],
        field_path="slides[kpi].summary",
        context_tokens_estimate=estimate_tokens(prompt),
    )


# ── Chart slide summaries ──────────────────────────────────────────────────────

def build_chart_slide_summary_prompts(metadata: SemanticMetadata) -> list[PromptItem]:
    items: list[PromptItem] = []
    for i, viz in enumerate(metadata.viz_recommendations[:2]):
        # Clean display names — no underscores in the prompt that T5 can echo back
        x = (viz.x_column or "category").replace("_", " ").title()
        y = (viz.y_column or "value").replace("_", " ").title()
        group = f" by {viz.group_by.replace('_', ' ').title()}" if viz.group_by else ""
        chart = viz.chart_type.value.replace("_", " ")

        # Rotate signals so each chart gets different context
        signals = build_narrative_context(metadata, max_signals=2, offset=i * 2)

        prompt = (
            f"{_ROLE}\n\n"
            f"Chart: {chart} of {y} over time{group}.\n"
            f"Data signals:\n{signals}\n"
            f"\nWrite one business insight this data reveals "
            f"(max 20 words, specific, no chart jargon, no technical column names):"
        )
        prompt = truncate_to_budget(prompt, 480)
        items.append(PromptItem(
            task_id=f"chart_slide_summary_{i}",
            task_type=PromptTaskType.NARRATIVE_SUMMARY,
            prompt=prompt,
            max_new_tokens=TOKEN_BUDGETS[PromptTaskType.NARRATIVE_SUMMARY],
            field_path=f"slides[chart_{i}].summary",
            context_tokens_estimate=estimate_tokens(prompt),
        ))
    return items


# ── Forecast slide commentary ─────────────────────────────────────────────────

def build_forecast_slide_prompt(metadata: SemanticMetadata) -> PromptItem | None:
    if not metadata.forecast_candidates:
        return None
    fc = metadata.forecast_candidates[0]
    ts_ctx = build_time_series_context(metadata)
    # Use only 1 signal to avoid T5 echoing concatenated signal pairs
    signal_ctx = build_narrative_context(metadata, max_signals=1, offset=3)

    prompt = (
        f"{_ROLE}\n\n"
        f"Forecasting: {fc.column.replace('_', ' ').title()}, {fc.suggested_horizon}-step Mamba SSM model.\n"
        f"Data profile: {ts_ctx}\n"
        f"Recent signal: {signal_ctx}\n"
        f"\nWrite a 2-sentence forecast commentary for executives. "
        f"State the expected trend direction and one business implication. No column names with underscores:"
    )
    prompt = truncate_to_budget(prompt, 600)
    return PromptItem(
        task_id="forecast_slide_summary",
        task_type=PromptTaskType.FORECAST_COMMENTARY,
        prompt=prompt,
        max_new_tokens=TOKEN_BUDGETS[PromptTaskType.FORECAST_COMMENTARY],
        field_path="slides[forecast].summary",
        context_tokens_estimate=estimate_tokens(prompt),
    )


# ── Strategic recommendations ──────────────────────────────────────────────────

def build_recommendation_prompts(
    metadata: SemanticMetadata,
    count: int = 3,
) -> list[PromptItem]:
    items: list[PromptItem] = []
    industry = metadata.industry_hint or "business"

    recommendation_themes = [
        ("growth",     "capitalise on the strongest growth opportunity"),
        ("risk",       "address the most critical risk or performance gap"),
        ("efficiency", "improve operational efficiency or profit margin"),
    ]

    for i, (theme, description) in enumerate(recommendation_themes[:count]):
        # Each recommendation gets a distinct signal window
        signal_ctx = build_narrative_context(metadata, max_signals=2, offset=i)

        prompt = (
            f"{_ROLE}\n\n"
            f"Industry: {industry}. Objective: {description}.\n"
            f"Data insight:\n{signal_ctx}\n"
            f"\nWrite ONE strategic recommendation (imperative, max 18 words, "
            f"specific action, no column names with underscores, no generic advice):"
        )
        prompt = truncate_to_budget(prompt, 500)
        items.append(PromptItem(
            task_id=f"recommendation_{i}",
            task_type=PromptTaskType.RECOMMENDATION,
            prompt=prompt,
            max_new_tokens=TOKEN_BUDGETS[PromptTaskType.RECOMMENDATION],
            field_path=f"slides[recommendations].recommendations[{i}]",
            context_tokens_estimate=estimate_tokens(prompt),
        ))
    return items


# ── Stat (climax) slide context ────────────────────────────────────────────────

def build_stat_slide_prompt(metadata: SemanticMetadata) -> PromptItem:
    industry = metadata.industry_hint or "business"
    signal_ctx = build_narrative_context(metadata, max_signals=1)

    prompt = (
        f"{_ROLE}\n\n"
        f"Industry: {industry}. This is the single most important number in the deck.\n"
        f"Headline signal:\n{signal_ctx}\n"
        f"\nWrite one punchy sentence (max 16 words) explaining why this number matters to "
        f"executives. No column names with underscores, no hedging:"
    )
    prompt = truncate_to_budget(prompt, 480)
    return PromptItem(
        task_id="stat_slide_context",
        task_type=PromptTaskType.NARRATIVE_SUMMARY,
        prompt=prompt,
        max_new_tokens=TOKEN_BUDGETS[PromptTaskType.NARRATIVE_SUMMARY],
        field_path="slides[stat].context",
        context_tokens_estimate=estimate_tokens(prompt),
    )


# ── Narrative slide text ───────────────────────────────────────────────────────

def build_narrative_slide_prompt(metadata: SemanticMetadata) -> PromptItem:
    industry = metadata.industry_hint or "business"
    signals = build_narrative_context(metadata, max_signals=3)
    kpi_ctx = build_kpi_context(metadata)

    prompt = (
        f"{_ROLE}\n\n"
        f"Industry: {industry}. {kpi_ctx}\n"
        f"Key data signals:\n{signals}\n"
        f"\nWrite a 3-sentence executive market analysis narrative for a consulting-style "
        f"presentation slide. Lead with macro trend, follow with regional or category "
        f"insight, close with forward-looking statement. No bullet points:"
    )
    prompt = truncate_to_budget(prompt, 600)
    return PromptItem(
        task_id="narrative_slide_text",
        task_type=PromptTaskType.NARRATIVE_SUMMARY,
        prompt=prompt,
        max_new_tokens=TOKEN_BUDGETS[PromptTaskType.NARRATIVE_SUMMARY],
        field_path="slides[narrative].text",
        context_tokens_estimate=estimate_tokens(prompt),
    )


# ── Full presentation PromptPackage ────────────────────────────────────────────

def build_presentation_prompt_package(
    metadata: SemanticMetadata,
    user_intent: str | None = None,
    verbosity: VerbosityMode = "medium",
) -> PromptPackage:
    # Deferred import: prompt_builder and schema_assembler are mutually dependent
    # at package-init time; importing cognition at call time avoids the cycle.
    from schema_assembler.cognition import get_profile, scale_tokens

    profile = get_profile(verbosity)
    package = PromptPackage(
        mode="presentation",
        dataset_id=metadata.dataset_id,
        industry_hint=metadata.industry_hint,
    )

    # Always present
    package.add(build_pres_title_prompt(metadata, user_intent))
    package.add(build_pres_subtitle_prompt(metadata))
    package.add(build_hero_narrative_prompt(metadata, user_intent))
    package.add(build_kpi_slide_summary_prompt(metadata))

    # Operational storytelling layer (charts / forecast / climax stat).
    if "chart0" in profile.beats:
        for item in build_chart_slide_summary_prompts(metadata):
            package.add(item)
    if "forecast" in profile.beats:
        fc_item = build_forecast_slide_prompt(metadata)
        if fc_item:
            package.add(fc_item)
    if "stat" in profile.beats:
        package.add(build_stat_slide_prompt(metadata))

    # Contextual analysis layer — only the strategy-deck mode reasons this deep.
    if profile.include_contextual_analysis:
        package.add(build_narrative_slide_prompt(metadata))
        for item in build_recommendation_prompts(metadata):
            package.add(item)

    # Technical-depth scaling: punchier prose for snapshots, fuller for strategy decks.
    for item in package.prompts:
        item.max_new_tokens = scale_tokens(item.max_new_tokens, profile)

    return package
