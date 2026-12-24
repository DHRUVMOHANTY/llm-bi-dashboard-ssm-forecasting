"""
Visual Intent Layer — the bridge from narrative cognition to visual cognition.

The narrative planner decides WHAT each slide says and its structural role
(slide_type, layout, emphasis). This module decides how each slide should FEEL
and how the eye should move through it — deterministically, from the same data.

Every slide carries a `visualIntent` block:

    {
      "visualWeight":   0.92,            # 0–1 — how much visual gravity this slide claims
      "mood":           "optimistic",    # emotional register (from finding severity / archetype)
      "hierarchy":      "hero",          # hero | primary | supporting | ambient
      "density":        "spacious",      # spacious | standard | compact (cognition mode)
      "pacingRole":     "climax",        # open | build | breather | climax | close
      "layoutStyle":    "cinematic",     # cinematic | editorial | analytical
      "attentionFlow":  "stat_reveal",   # where attention enters and travels
      "cinematicLevel": 0.95,            # 0–1 — full-bleed drama vs information density
    }

The frontend `visual_cognition` resolver consumes this to derive concrete per-slide
rendering (glow intensity, heading scale, accent strength, reveal pacing) — so the
renderer DERIVES layout from visual cognition rather than deciding blindly.

Deterministic, pure, O(1) per slide — computed at generation time, never per render.
"""
from __future__ import annotations

from typing import Any

# Base visual gravity per slide type (before findings + emphasis nudges).
_BASE_WEIGHT: dict[str, float] = {
    "hero": 0.85, "stat": 1.0, "summary": 0.7, "chart": 0.65,
    "kpi": 0.6, "forecast": 0.58, "insight": 0.52, "recommendation": 0.5,
    "narrative": 0.45,
}

# Base cinematic level per slide type (full-bleed drama vs dense information).
_BASE_CINEMATIC: dict[str, float] = {
    "stat": 1.0, "hero": 0.9, "summary": 0.62, "chart": 0.6,
    "forecast": 0.55, "kpi": 0.4, "narrative": 0.4,
    "insight": 0.35, "recommendation": 0.35,
}

# Layout nudges to the cinematic level (a full-bleed chart is more cinematic than a split).
_LAYOUT_CINEMATIC_DELTA: dict[str, float] = {
    "full": 0.2, "spotlight": 0.15, "default": 0.0, "split": -0.05, "grid": -0.1,
}

# Finding severity → emotional register.
_SEVERITY_MOOD: dict[str, str] = {
    "positive": "optimistic",
    "negative": "urgent",
    "warning": "cautious",
    "info": "neutral",
}

# Archetype → fallback mood when a slide has no findings of its own.
_ARCHETYPE_MOOD: dict[str, str] = {
    "growth_story": "optimistic",
    "risk_alert": "urgent",
    "turnaround": "balanced",
    "opportunity": "curious",
    "steady_state": "calm",
}

# Slide type → how attention enters and travels the slide.
_ATTENTION_FLOW: dict[str, str] = {
    "stat": "stat_reveal",
    "hero": "title_left",
    "narrative": "text_to_aside",
    "insight": "card_grid",
    "recommendation": "list_flow",
    "summary": "list_centered",
}


def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def _hierarchy(weight: float) -> str:
    if weight >= 0.8:
        return "hero"
    if weight >= 0.55:
        return "primary"
    if weight >= 0.35:
        return "supporting"
    return "ambient"


def _layout_style(cinematic: float) -> str:
    if cinematic >= 0.7:
        return "cinematic"
    if cinematic >= 0.45:
        return "editorial"
    return "analytical"


def _pacing_role(slide_type: str, position: int, total: int) -> str:
    if slide_type == "stat":
        return "climax"
    if position == 0 or slide_type == "hero":
        return "open"
    if position >= total - 1 or slide_type == "summary":
        return "close"
    if slide_type in ("narrative", "insight"):
        return "breather"
    return "build"


def _attention_flow(slide_type: str, layout: str) -> str:
    if slide_type == "chart":
        return "chart_dominant" if layout == "full" else "chart_to_text"
    if slide_type == "forecast":
        return "chart_dominant"
    if slide_type == "kpi":
        return "spotlight_to_grid" if layout == "spotlight" else "kpi_grid"
    return _ATTENTION_FLOW.get(slide_type, "centered")


def compute_visual_intent(
    bp: Any,
    archetype: Any,
    density: str,
    position: int,
    total: int,
) -> dict[str, Any]:
    """Derive a slide's visual intent from its blueprint + story context.

    `bp` is a narrative_planner.SlideBlueprint (slide_type/layout/emphasis/findings).
    `archetype` is the chosen Archetype (id). `density` is the cognition density token.
    `position`/`total` locate the slide in the deck for pacing.
    """
    slide_type = bp.slide_type
    layout = getattr(bp, "layout", "default") or "default"
    emphasis = getattr(bp, "emphasis", "normal") or "normal"
    findings = getattr(bp, "findings", None) or []
    top = findings[0] if findings else None

    # ── visualWeight: type baseline, modulated by the slide's top finding score ──
    base = _BASE_WEIGHT.get(slide_type, 0.5)
    score_factor = 0.65 + 0.35 * (_clamp((top.score if top else 0.0) / 100.0))
    weight = base * score_factor
    if emphasis == "hero":
        weight = max(weight, 0.85)
    elif emphasis == "aside":
        weight *= 0.7
    weight = round(_clamp(weight, 0.2, 1.0), 2)

    # ── mood: slide's own finding severity, else the archetype's register ──
    if top is not None:
        mood = _SEVERITY_MOOD.get(top.severity, "neutral")
    else:
        mood = _ARCHETYPE_MOOD.get(getattr(archetype, "id", ""), "neutral")

    # ── cinematicLevel: type baseline + layout nudge, lifted slightly by weight ──
    cinematic = _BASE_CINEMATIC.get(slide_type, 0.4)
    cinematic += _LAYOUT_CINEMATIC_DELTA.get(layout, 0.0)
    cinematic += 0.1 * (weight - 0.5)  # heavier slides lean more cinematic
    cinematic = round(_clamp(cinematic), 2)

    return {
        "visualWeight": weight,
        "mood": mood,
        "hierarchy": _hierarchy(weight),
        "density": density,
        "pacingRole": _pacing_role(slide_type, position, total),
        "layoutStyle": _layout_style(cinematic),
        "attentionFlow": _attention_flow(slide_type, layout),
        "cinematicLevel": cinematic,
    }
