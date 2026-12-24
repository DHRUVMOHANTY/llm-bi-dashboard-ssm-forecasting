"""
Schema validation and auto-repair for assembled dashboard/presentation schemas.

Design principle: never raises — always returns a valid schema.

Repair priority:
  1. Required string fields (title, description, text) — filled from SemanticMetadata
  2. Required list fields (kpis, insights, recommendations) — filled with minimal stubs
  3. computedData — filled with zero/empty structs if missing
  4. Layout integrity — orphaned widgetId entries are removed
"""
from __future__ import annotations

import logging
from typing import Any

from semantic_parser.models import SemanticMetadata

logger = logging.getLogger(__name__)


# ── Dashboard repair ───────────────────────────────────────────────────────────

def repair_dashboard(
    schema: dict[str, Any],
    metadata: SemanticMetadata,
) -> dict[str, Any]:
    """Validate and auto-repair a DashboardSchema dict in-place. Returns the schema."""
    industry = metadata.industry_hint or "Business"
    kpis = ", ".join(metadata.kpi_candidates[:2]) if metadata.kpi_candidates else "key metrics"

    # ── Top-level required fields ──────────────────────────────────────────────
    if not _is_valid_text(schema.get("title"), min_len=4):
        schema["title"] = f"{industry} Analytics Dashboard"
        logger.debug("Repaired: dashboard title")

    if not _is_valid_text(schema.get("description")):
        schema["description"] = (
            f"{metadata.row_count}-row {industry} dataset with "
            f"{len(metadata.measures)} measures and {len(metadata.dimensions)} dimensions. "
            f"Tracking {kpis}."
        )

    if not schema.get("dashboardId"):
        schema["dashboardId"] = f"generated-{(metadata.dataset_id or 'unknown')[:8]}"

    if not schema.get("industry"):
        schema["industry"] = industry

    # ── Sections ───────────────────────────────────────────────────────────────
    for section in schema.get("sections", []):
        if not _is_valid_text(section.get("title"), min_len=3):
            section["title"] = section.get("id", "section").replace("_", " ").title()
            logger.debug("Repaired section title: %s", section.get("id"))
        if not section.get("description"):
            section["description"] = ""

    # ── Widgets ────────────────────────────────────────────────────────────────
    widget_ids: set[str] = set()
    for widget in schema.get("widgets", []):
        wid = widget.get("id", "")
        widget_ids.add(wid)
        wtype = widget.get("type", "")

        # All widgets need a title
        if not _is_valid_text(widget.get("title"), min_len=3):
            widget["title"] = _widget_title_fallback(widget, metadata)
            logger.debug("Repaired widget title: %s", wid)

        if wtype == "insight":
            if not _is_valid_text(widget.get("text"), min_len=5):
                idx = _trailing_index(wid)
                if idx < len(metadata.narrative_signals):
                    widget["text"] = metadata.narrative_signals[idx].description
                else:
                    widget["text"] = "Significant trend detected in the dataset."
                logger.debug("Repaired insight text: %s", wid)
            if not widget.get("severity"):
                widget["severity"] = "info"

        if wtype == "kpi":
            if not widget.get("computedData"):
                widget["computedData"] = {"value": 0}
            if not widget.get("metric"):
                widget["metric"] = ""

        if wtype == "chart":
            if not widget.get("computedData"):
                widget["computedData"] = {}
            if not widget.get("chartType"):
                widget["chartType"] = "bar"

        if wtype == "forecast":
            if not widget.get("computedData"):
                widget["computedData"] = {
                    "historical": [], "forecast": [], "lower": [],
                    "upper": [], "anomalies": [], "labels": [],
                }
            if not widget.get("metric"):
                widget["metric"] = (
                    metadata.forecast_candidates[0].column
                    if metadata.forecast_candidates else ""
                )

        if wtype == "table":
            if not widget.get("computedData"):
                widget["computedData"] = {"rows": [], "total": 0}
            if not widget.get("columns"):
                widget["columns"] = []

    # ── Layout integrity ───────────────────────────────────────────────────────
    valid_layouts = []
    for entry in schema.get("layouts", []):
        wid = entry.get("widgetId", "")
        # __section_* are virtual entries — always valid
        if wid.startswith("__section_") or wid in widget_ids:
            valid_layouts.append(entry)
        else:
            logger.debug("Removed orphaned layout entry: %s", wid)
    schema["layouts"] = valid_layouts

    return schema


# ── Presentation repair ────────────────────────────────────────────────────────

def repair_presentation(
    schema: dict[str, Any],
    metadata: SemanticMetadata,
) -> dict[str, Any]:
    """Validate and auto-repair a PresentationSchema dict in-place. Returns the schema."""
    industry = metadata.industry_hint or "Business"

    if not _is_valid_text(schema.get("title"), min_len=4):
        schema["title"] = f"{industry} Business Intelligence Report"
    if not _is_valid_text(schema.get("subtitle")):
        schema["subtitle"] = "AI-Generated Analytics Presentation"
    if not schema.get("presentationId"):
        schema["presentationId"] = f"pres-{(metadata.dataset_id or 'unknown')[:8]}"

    for i, slide in enumerate(schema.get("slides", [])):
        stype = slide.get("type", "")

        if not _is_valid_text(slide.get("title"), min_len=3):
            slide["title"] = _slide_title_fallback(stype, industry, i)
            logger.debug("Repaired slide title: index=%d type=%s", i, stype)

        if stype == "hero":
            if not _is_valid_text(slide.get("description")):
                slide["description"] = (
                    f"AI-generated analysis of {metadata.row_count} records "
                    f"across {metadata.column_count} dimensions in the {industry} sector."
                )

        if stype == "kpi":
            if not slide.get("kpis"):
                slide["kpis"] = [{"label": "Key Metric", "value": "N/A", "trend": "neutral"}]
            if not _is_valid_text(slide.get("subtitle")):
                slide["subtitle"] = ""

        if stype == "chart":
            if not _is_valid_text(slide.get("summary")):
                slide["summary"] = "Chart visualises key trends in the dataset."
            if not slide.get("computedData"):
                slide["computedData"] = {}
            if not slide.get("chartType"):
                slide["chartType"] = "bar"

        if stype == "forecast":
            if not _is_valid_text(slide.get("summary")):
                slide["summary"] = "Mamba SSM forecast projects future trajectory based on historical patterns."
            if not slide.get("computedData"):
                slide["computedData"] = {"historical": [], "forecast": [], "lower": [], "upper": [], "labels": []}

        if stype == "insight":
            if not slide.get("insights"):
                slide["insights"] = [{"text": "Key trends identified from data analysis.", "severity": "info"}]

        if stype == "narrative":
            if not _is_valid_text(slide.get("text"), min_len=10):
                slide["text"] = (
                    f"Analysis of {metadata.row_count} data points reveals measurable performance trends "
                    f"in the {industry} sector. Key metrics exhibit variance that warrants strategic attention. "
                    f"Forward indicators suggest continued monitoring is advisable."
                )

        if stype == "recommendation":
            recs = slide.get("recommendations", [])
            if not recs:
                slide["recommendations"] = [
                    {"title": f"Recommendation {j+1}", "description": "Action identified from data analysis.",
                     "priority": "high", "impact": "medium", "effort": "medium"}
                    for j in range(3)
                ]
            else:
                for j, rec in enumerate(recs):
                    if not _is_valid_text(rec.get("title"), min_len=3):
                        rec["title"] = f"Recommendation {j + 1}"
                    if not _is_valid_text(rec.get("description"), min_len=5):
                        rec["description"] = "Action item identified from data analysis."

        if stype == "summary":
            if not slide.get("points"):
                slide["points"] = [
                    f"Dataset: {metadata.row_count} records, {metadata.column_count} fields",
                ]
            if not _is_valid_text(slide.get("conclusion")):
                slide["conclusion"] = f"{industry} data shows trends requiring strategic attention."

    schema["slideCount"] = len(schema.get("slides", []))
    return schema


# ── Internal helpers ───────────────────────────────────────────────────────────

def _is_valid_text(value: Any, min_len: int = 1) -> bool:
    return isinstance(value, str) and len(value.strip()) >= min_len


def _widget_title_fallback(widget: dict[str, Any], metadata: SemanticMetadata) -> str:
    wtype = widget.get("type", "")
    metric = widget.get("metric", "")
    if metric:
        for m in metadata.measures:
            if m.column == metric:
                return m.suggested_title
        return metric.replace("_", " ").title()
    if wtype == "kpi":
        return "Key Metric"
    if wtype == "chart":
        ct = widget.get("chartType", "chart").replace("_", " ").title()
        y = widget.get("yAxis", "value").replace("_", " ").title()
        return f"{ct}: {y}"
    if wtype == "insight":
        return "Business Insight"
    if wtype == "forecast":
        return "Revenue Forecast"
    if wtype == "table":
        return "Data Summary"
    return "Dashboard Widget"


def _slide_title_fallback(stype: str, industry: str, index: int) -> str:
    return {
        "hero": f"{industry} Analytics Report",
        "kpi": "Executive KPI Summary",
        "stat": "Headline Metric",
        "chart": f"Performance Analysis {index}",
        "forecast": "Predictive Forecast",
        "insight": "Business Insights",
        "narrative": "Market Analysis",
        "recommendation": "Strategic Recommendations",
        "summary": "Key Takeaways",
    }.get(stype, f"Slide {index + 1}")


def _trailing_index(widget_id: str) -> int:
    """Extract trailing numeric index from 'insight_2' → 2."""
    parts = widget_id.rsplit("_", 1)
    if len(parts) == 2 and parts[1].isdigit():
        return int(parts[1])
    return 0
