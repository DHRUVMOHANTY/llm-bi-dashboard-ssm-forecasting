"""
Phase 34 — Fact harvesting.

Populate a :class:`FactRegistry` from already-generated surface schemas. This is how the
governance layer learns what each surface actually rendered without recomputing anything.

Two harvest modes:
  * STRUCTURED — pull raw numbers from KPI/forecast widgets and metric lists (lossless).
  * PROSE      — regex-scan narrative text for "<metric> rose 22.5% year-over-year" style
                 figures. This is what catches a contradiction that only exists in words
                 (e.g. the memo's "+22.5% YoY" that disagrees with the dashboard's -3.7%).

HONEST LIMITATION: rendered value strings ("$2.3K") are lossy; structured harvest prefers
raw numeric fields (computedData.value, changePercent, metric `change`). Prose harvest is
best-effort pattern matching, not full NLU.
"""
from __future__ import annotations

import re

from trust_layer.metric_context_registry import MetricContext

from . import models as M
from .models import Fact, FactRegistry

# ── prose patterns ────────────────────────────────────────────────────────────────
# "<metric> rose/grew/declined/fell/down/up 22.5% year-over-year"
_YOY_RE = re.compile(
    r"([A-Z][A-Za-z %/]{1,40}?)\s+(?:rose|grew|increased|declined|fell|dropped|decreased|moved|"
    r"down|up|gained?)\s+(?:by\s+)?([+-]?\d+(?:\.\d+)?)\s*%[^.]*?"
    r"(year-over-year|yoy|vs\.?\s+prior\s+year|per\s+annum)", re.IGNORECASE)
# "<metric> ... projected to decline 11% over the next 12"
_FC_RE = re.compile(
    r"([A-Z][A-Za-z %/]{1,40}?)\s+(?:is\s+)?projected to\s+(?:decline|fall|drop|grow|rise|increase)\s+"
    r"(?:by\s+)?([+-]?\d+(?:\.\d+)?)\s*%[^.]*?(?:next|over)", re.IGNORECASE)
# "<entity> accounts for 22% of <metric>"  → SEGMENT_SHARE on <metric>
_SHARE_RE = re.compile(
    r"accounts for\s+(\d+(?:\.\d+)?)\s*%\s+of\s+([A-Z][A-Za-z %/]{1,40})", re.IGNORECASE)
# "... accounts for 100% of the change"   → CONTRIBUTION
_CONTRIB_RE = re.compile(
    r"([A-Z][A-Za-z %/]{1,40}?)[^.]*?accounts for\s+(\d+(?:\.\d+)?)\s*%\s+of the change",
    re.IGNORECASE)


def _decline_words(span: str) -> bool:
    return bool(re.search(r"declin|fell|drop|decreas|down|reduc", span, re.IGNORECASE))


def harvest_text(text: str, surface: str) -> list[Fact]:
    """Best-effort extraction of comparison figures from narrative prose."""
    if not text:
        return []
    facts: list[Fact] = []
    for m in _YOY_RE.finditer(text):
        metric = m.group(1).strip(" .,")
        val = float(m.group(2))
        # If the verb implies decline but the captured number is unsigned, make it negative.
        if val > 0 and _decline_words(text[max(0, m.start()): m.end()]):
            val = -val
        facts.append(Fact(metric=metric, value=val, unit="%", timeframe="YoY",
                          comparison_base=M.YOY, grain="annual", context=MetricContext.YOY,
                          source=surface))
    for m in _FC_RE.finditer(text):
        metric = m.group(1).strip(" .,")
        val = float(m.group(2))
        if val > 0 and _decline_words(text[max(0, m.start()): m.end()]):
            val = -val
        facts.append(Fact(metric=metric, value=val, unit="%", timeframe="next_12_periods",
                          comparison_base=M.FORECAST, grain="monthly",
                          context=MetricContext.FORECAST_DELTA, source=surface))
    for m in _CONTRIB_RE.finditer(text):
        metric = m.group(1).strip(" .,")
        facts.append(Fact(metric=metric, value=float(m.group(2)), unit="%", timeframe="period",
                          comparison_base=M.CONTRIBUTION, grain="total",
                          context=MetricContext.CONTRIBUTION, source=surface))
    for m in _SHARE_RE.finditer(text):
        metric = m.group(2).strip(" .,")
        facts.append(Fact(metric=metric, value=float(m.group(1)), unit="%", timeframe="period",
                          comparison_base=M.SHARE, grain="total",
                          context=MetricContext.SEGMENT_SHARE, source=surface))
    return facts


def harvest_dashboard(schema: dict) -> list[Fact]:
    """Structured harvest of dashboard KPI + forecast widgets (raw numeric fields)."""
    facts: list[Fact] = []
    for w in (schema or {}).get("widgets", []):
        if w.get("type") != "kpi":
            continue
        metric = w.get("metric") or w.get("title") or ""
        cd = w.get("computedData") or {}
        val = cd.get("value")
        fmt = w.get("format", "number")
        unit = "USD" if fmt == "currency" else ("%" if fmt == "percent" else "count")
        is_forecast = str(w.get("title", "")).lower().startswith("projected") or w.get("grainLabel")
        if val is not None and not is_forecast:
            facts.append(Fact(metric=metric, value=float(val), unit=unit, timeframe="current",
                              comparison_base=M.ABSOLUTE, grain="total",
                              context=MetricContext.CURRENT, source="dashboard"))
        if is_forecast and val is not None:
            grain = (w.get("grainLabel") or "per quarter").replace("per ", "").strip() or "quarter"
            facts.append(Fact(metric=metric, value=float(val), unit=unit, timeframe="horizon",
                              comparison_base=M.FORECAST, grain=grain,
                              context=MetricContext.FORECAST, source="dashboard"))
        chg = cd.get("changePercent")
        if chg is not None:
            label = ((w.get("comparison") or {}).get("label") or "").lower()
            ctx = MetricContext.FORECAST_DELTA if is_forecast else MetricContext.YOY
            facts.append(Fact(metric=metric, value=float(chg), unit="%",
                              timeframe="next_12_periods" if is_forecast else "YoY",
                              comparison_base=M.FORECAST if is_forecast else M.YOY,
                              grain="monthly" if is_forecast else "annual",
                              context=ctx, source="dashboard"))
    return facts


def harvest_metric_list(schema: dict, surface: str) -> list[Fact]:
    """Structured harvest of a memo/presentation `metrics` list ({label, change, format})."""
    facts: list[Fact] = []
    for m in (schema or {}).get("metrics", []):
        metric = m.get("label") or ""
        chg = m.get("change")
        if chg is None:
            continue
        tf = (m.get("timeframe") or "YoY")
        facts.append(Fact(metric=metric, value=float(chg), unit="%", timeframe=tf,
                          comparison_base=M.YOY, grain="annual",
                          context=MetricContext.YOY, source=surface))
    return facts


def _collect_text(schema: dict) -> str:
    """Flatten the strings worth scanning from a surface schema."""
    out: list[str] = []
    def walk(o):
        if isinstance(o, str):
            out.append(o)
        elif isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(schema or {})
    return "\n".join(out)


def harvest_package(dashboard: dict | None = None,
                    presentation: dict | None = None,
                    memo: dict | None = None) -> FactRegistry:
    """Build one FactRegistry from all three generated surfaces (structured + prose)."""
    reg = FactRegistry()
    if dashboard:
        for f in harvest_dashboard(dashboard):
            reg.register(f)
        for f in harvest_text(_collect_text(dashboard), "dashboard"):
            reg.register(f)
    if presentation:
        for f in harvest_metric_list(presentation, "presentation"):
            reg.register(f)
        for f in harvest_text(_collect_text(presentation), "presentation"):
            reg.register(f)
    if memo:
        for f in harvest_metric_list(memo, "memo"):
            reg.register(f)
        for f in harvest_text(_collect_text(memo), "memo"):
            reg.register(f)
    return reg
