"""
Phase 29B.4 — the Decision-First Consumption engine.

Projects a finished AnalyticsBundle into one ordered, surface-agnostic decision block:

    Executive Briefing → Drivers → Risks → Recommendations → Forecast Outlook

No new analysis. Every field is a re-statement of intelligence the bundle already carries
(figures, drivers, risks, recommendations_v2, forecasts, narrative arc). The honest empty-state
rules are enforced here so no surface fabricates content:
  - drivers/risks/recommendations empty → a stated placeholder, never an invented item.
  - all three empty → a single fallback ("Business performance is stable …").
"""
from __future__ import annotations

import re

from .models import DecisionLayer, ExecutiveBriefing

_NO_DRIVERS = "No material drivers identified."
_NO_RISKS = "No material risks identified."
_NO_RECS = "No high-confidence strategic actions identified."
_FALLBACK = ("Business performance is stable with no material drivers, risks, or actions "
             "identified.")


# ── Public API ───────────────────────────────────────────────────────────────────

def build_decision_layer(bundle, *, ranking=None, metric: str | None = None) -> DecisionLayer:
    """Project a bundle into the ordered decision-first layer. Pure (no I/O).

    ``metric`` — RFC-001 (Rendering Coherence Audit, Repair Priority Item 1): the canonical,
    already-selected executive headline metric (``ca.metric``), when the caller has one. When
    supplied, it is used directly as the forecast-outlook/briefing lead metric and ``_lead_metric``
    is not called at all. When omitted (``None``, the default), behavior is byte-identical to
    before this RFC — every existing caller that doesn't pass it is unaffected."""
    if bundle is None:
        return DecisionLayer(fallback=_FALLBACK,
                             empty_messages={"drivers": _NO_DRIVERS, "risks": _NO_RISKS,
                                             "recommendations": _NO_RECS})

    drivers = list(getattr(bundle, "drivers", None) or [])
    risks = list(getattr(bundle, "risks", None) or [])
    recs = list(getattr(bundle, "recommendations_v2", None) or [])
    figures = getattr(bundle, "figures", None)
    forecasts = getattr(bundle, "forecasts", None) or {}
    archetype = getattr(bundle, "archetype_id", None)
    lead = metric if metric else _lead_metric(figures, drivers, risks, ranking)

    outlook = _forecast_outlook(lead, figures, forecasts)
    drv_cards = [_driver_card(d) for d in _ordered_drivers(drivers)]
    risk_cards = [_risk_card(r) for r in sorted(risks, key=lambda r: -_get(r, "score", 0.0))]
    # Drop malformed recs (no title AND no action) so the surface never renders a blank
    # recommendation card — an expectedImpact with no action is not an actionable recommendation.
    rec_cards = [c for c in (_rec_card(r) for r in sorted(recs, key=lambda r: -_get(r, "score", 0.0)))
                 if (c.get("title") or "").strip() or (c.get("action") or "").strip()]
    # Work Item 5 — every section must contribute a NEW business insight. Drivers/risks/
    # recommendations are the three most text-heavy cards this layer assembles, and they
    # naturally converge on near-identical phrasing when they all cite the same underlying
    # metric move (Phase 71 F004, duplicated reasoning in 33% of dashboards). Suppress a card's
    # narrative text with a short cross-reference when it restates evidence an earlier card
    # already gave — never touches title/type/scores, only the repeated prose.
    _dedupe_narrative_blocks(drv_cards, risk_cards, rec_cards)

    nothing_material = not drivers and not risks and not recs
    briefing = _briefing(archetype, drivers, risks, recs, outlook, nothing_material)

    return DecisionLayer(
        briefing=briefing,
        drivers=drv_cards,
        risks=risk_cards,
        recommendations=rec_cards,
        forecast_outlook=outlook,
        fallback=_FALLBACK if nothing_material else None,
        empty_messages={"drivers": _NO_DRIVERS, "risks": _NO_RISKS, "recommendations": _NO_RECS},
    )


def decision_layer_block(bundle, *, ranking=None, metric: str | None = None) -> dict:
    """camelCase schema block the frontend renders. Attached by every surface as schema['decisionLayer'].

    ``metric`` — see :func:`build_decision_layer`; ``None`` (default) reproduces pre-RFC-001
    behavior exactly."""
    dl = build_decision_layer(bundle, ranking=ranking, metric=metric)
    return {
        "briefing": {
            "summary": dl.briefing.summary,
            "keyTakeaways": [t for t in dl.briefing.key_takeaways if t and t.strip()],
            "confidence": dl.briefing.confidence,
        },
        "drivers": dl.drivers,
        "risks": dl.risks,
        "recommendations": dl.recommendations,
        "forecastOutlook": dl.forecast_outlook,
        "fallback": dl.fallback,
        "emptyMessages": {
            "drivers": _NO_DRIVERS, "risks": _NO_RISKS, "recommendations": _NO_RECS,
        },
        "order": dl.order,
    }


# ── Work Item 5: cross-block narrative dedup ───────────────────────────────────────

_DUP_SIMILARITY = 0.6
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> set:
    return set(_TOKEN_RE.findall((text or "").lower()))


def _similar(a: str, b: str) -> bool:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return False
    return len(ta & tb) / len(ta | tb) > _DUP_SIMILARITY


def _dedupe_narrative_blocks(drv_cards: list[dict], risk_cards: list[dict], rec_cards: list[dict]) -> None:
    """Same token-Jaccard approach ``analytics_evaluation.duplication_evaluator`` uses to grade
    this (kept as a small local helper, not an import, since evaluation code depends on
    production code and never the other way around). Checked in Drivers → Risks →
    Recommendations order (the mission's own section order) against every block seen so far,
    regardless of type, so a recommendation restating a driver's evidence is caught too."""
    seen: list[tuple[str, str]] = []
    for cards, text_key in ((drv_cards, "evidence"), (risk_cards, "impact"), (rec_cards, "rationale")):
        for c in cards:
            text = c.get(text_key)
            if not isinstance(text, str) or not text.strip():
                continue
            dup_label = next((label for label, seen_text in seen if _similar(text, seen_text)), None)
            if dup_label is not None:
                c[text_key] = (f"Restates the same evidence already covered under \"{dup_label}\" — "
                               f"see that section for detail.")
            else:
                seen.append((c.get("title") or "an earlier section", text))


# ── Section cards (re-statement only) ─────────────────────────────────────────────

def _ordered_drivers(drivers: list) -> list:
    """Highest impact first — concentration/dependency lead, then by |contribution|."""
    def key(d):
        lead = 1 if _get(d, "driver_type", "") in ("concentration", "dependency") else 0
        return (-lead, -abs(_get(d, "contribution_pct", 0.0) or 0.0))
    return sorted(drivers, key=key)


def _driver_card(d) -> dict:
    return {
        "title": _driver_title(d),
        "type": _get(d, "driver_type", ""),
        "contributionPct": _get(d, "contribution_pct", None),
        "direction": _get(d, "direction", ""),
        "confidence": _get(d, "confidence", None),
        "evidence": _get(d, "explanation", ""),
        "metric": _get(d, "metric", None),
        "dimensionValue": _get(d, "dimension_value", None),
    }


def _risk_card(r) -> dict:
    return {
        "title": _get(r, "title", ""),
        "type": _get(r, "type", ""),
        "severity": _get(r, "severity", None),
        "severityLabel": _get(r, "severity_label", ""),
        "confidence": _get(r, "confidence", None),
        "impact": _get(r, "impact", ""),
        "timeframe": _get(r, "timeframe", ""),
        "evidence": _get(r, "evidence", []) or [],
        "metric": _get(r, "metric", None),
    }


def _rec_card(r) -> dict:
    return {
        "title": _get(r, "title", ""),
        "type": _get(r, "type", ""),
        "action": _get(r, "action", ""),
        "rationale": _get(r, "rationale", ""),
        "expectedImpact": _get(r, "expected_impact", ""),
        "urgency": _get(r, "urgency", ""),
        "confidence": _get(r, "confidence", None),
        "metric": _get(r, "metric", None),
        "supportingDrivers": _get(r, "supporting_drivers", []) or [],
        "supportingRisks": _get(r, "supporting_risks", []) or [],
        "supportingForecasts": _get(r, "supporting_forecasts", []) or [],
    }


def _forecast_outlook(metric, figures, forecasts) -> dict | None:
    """Lead with the implication: 'Revenue is projected to grow 14% over the next 12 months.'"""
    fig = figures.get(metric) if (figures is not None and metric) else None
    fc = forecasts.get(metric) if metric else None
    growth = _get(fig, "forecast_growth", None)
    horizon = _get(fig, "forecast_horizon", None) or 12
    if growth is None:
        return None
    grain = _get(fc, "grain", "month") or "month"
    statement = (f"{metric} is projected to {'grow' if growth >= 0 else 'decline'} "
                 f"{abs(growth):.0f}% over the next {horizon} {grain}s.")
    label = _get(fc, "quality_label", None)
    best = _get(fc, "scenario_best", None)
    worst = _get(fc, "scenario_worst", None)
    scenario = None
    if best is not None and worst is not None:
        scenario = {"best": best, "worst": worst,
                    "text": f"Best case {best:,.0f}, worst case {worst:,.0f}."}
    return {
        "metric": metric,
        "statement": statement,
        "growthPct": growth,
        "horizon": horizon,
        "confidence": _get(fc, "confidence", None),
        "confidenceLabel": label,
        "scenarioRange": scenario,
    }


# ── Executive briefing (≤5 bullets, what happened + why it matters) ───────────────

_MATERIAL_FC = 5.0   # a forecast worth surfacing in the briefing even when nothing else moved


def _briefing(archetype, drivers, risks, recs, outlook, nothing_material) -> ExecutiveBriefing:
    if nothing_material:
        # Nothing material in the past — but a materially positive/negative FORECAST is still
        # real intelligence worth leading with, so the briefing never contradicts a visible outlook.
        growth = (outlook or {}).get("growthPct")
        if outlook and growth is not None and abs(growth) >= _MATERIAL_FC:
            conf = outlook.get("confidence")
            return ExecutiveBriefing(
                summary=f"{_FALLBACK} {outlook['statement']}",
                key_takeaways=[_FALLBACK, outlook["statement"]],
                confidence=round(float(conf), 3) if conf is not None else 0.4)
        return ExecutiveBriefing(summary=_FALLBACK, key_takeaways=[_FALLBACK], confidence=0.4)

    takeaways: list[str] = []
    confidences: list[float] = []

    situation = _situation_line(archetype, drivers, outlook)
    if situation:
        takeaways.append(situation)

    od = _ordered_drivers(drivers)
    if od:
        d = od[0]
        confidences.append(_get(d, "confidence", 0.6) or 0.6)
        takeaways.append(_get(d, "explanation", "") or _driver_title(d))

    if risks:
        r = max(risks, key=lambda r: -(-_get(r, "score", 0.0)))  # highest score
        r = sorted(risks, key=lambda r: -_get(r, "score", 0.0))[0]
        confidences.append(_get(r, "confidence", 0.6) or 0.6)
        takeaways.append(_get(r, "impact", "") or _get(r, "title", ""))

    if recs:
        rc = sorted(recs, key=lambda r: -_get(r, "score", 0.0))[0]
        confidences.append(_get(rc, "confidence", 0.6) or 0.6)
        takeaways.append(f"Recommended: {_get(rc, 'action', '') or _get(rc, 'title', '')}")

    if outlook and outlook.get("statement"):
        c = outlook.get("confidence")
        if c is not None:
            confidences.append(float(c))
        takeaways.append(outlook["statement"])

    takeaways = [t.strip() for t in takeaways if t and t.strip()][:5]
    confidence = round(sum(confidences) / len(confidences), 3) if confidences else 0.5
    summary = " ".join(takeaways[:3])
    return ExecutiveBriefing(summary=summary, key_takeaways=takeaways, confidence=confidence)


def _situation_line(archetype, drivers, outlook) -> str:
    """A one-line 'what happened' framing from the archetype + lead driver direction."""
    metric = None
    direction = None
    od = _ordered_drivers(drivers)
    if od:
        metric = _get(od[0], "metric", None)
        direction = _get(od[0], "direction", None)
    if metric is None and outlook:
        metric = outlook.get("metric")
    frames = {
        "growth_story": f"{metric or 'The business'} is growing, with clear contributing drivers.",
        "risk_alert": f"{metric or 'The business'} shows adverse movement that needs attention.",
        "turnaround": f"{metric or 'The business'} is mixed — strength and weakness coexist.",
        "opportunity": f"{metric or 'The business'} shows an exploitable opportunity.",
        "steady_state": f"{metric or 'The business'} is broadly stable.",
    }
    return frames.get(archetype or "", frames["steady_state"])


# ── Helpers ──────────────────────────────────────────────────────────────────────

def _driver_title(d) -> str:
    metric = _get(d, "metric", "") or "Metric"
    dtype = _get(d, "driver_type", "")
    value = _get(d, "dimension_value", None)
    direction = "growth" if _get(d, "direction", "") == "positive" else "decline"
    if value:
        return f"{value} — {metric} {direction} driver"
    if dtype in ("volume", "rate"):
        return f"{metric} {direction} driven by {dtype}"
    return f"{metric} {direction} driver"


def _lead_metric(figures, drivers, risks, ranking) -> str | None:
    if figures is not None and getattr(figures, "lead_forecast_metric", None):
        return figures.lead_forecast_metric
    for seq in (drivers or [], risks or []):
        for x in seq:
            m = _get(x, "metric", None)
            if m:
                return m
    if ranking is not None:
        strat = sorted((p for p in ranking.profiles if p.tier == 1),
                       key=lambda p: (-p.importance_score, p.name))
        if strat:
            return strat[0].name
    return None


def _get(obj, name, default=None):
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)
