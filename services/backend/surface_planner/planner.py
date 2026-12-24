"""
Surface planner — intent × plan → SurfaceDirective (the design language).

Pure deterministic mapping. Chooses the visual register the way a designer would brief a
deck/dashboard for a given audience and story, then exposes it as ids the frontend design
stores already understand.
"""
from __future__ import annotations

from typing import Any

from communication_planner.models import CommunicationPlan
from intent_engine.models import CommunicationIntent
from .models import SurfaceDirective

# Accent grade (frontend colorGrades ids) → resolved swatch hex for the preview.
_ACCENT_HEX: dict[str, str] = {
    "aurora": "#22d3ee", "emerald": "#34d399", "violet": "#a78bfa", "azure": "#60a5fa",
    "amber": "#fbbf24", "rose": "#fb7185", "gold": "#e8c86d",
}

# Story → accent (urgency/optimism), wins over the audience default.
_ARCHETYPE_ACCENT: dict[str, str] = {
    "growth_story": "emerald", "risk_alert": "rose", "turnaround": "amber",
    "opportunity": "azure", "steady_state": "violet",
}
_AUDIENCE_ACCENT: dict[str, str] = {
    "investor": "emerald", "board": "gold", "executive": "azure",
    "operations": "azure", "general": "violet",
}

# Presentation style mode by audience (a matching register exists for each).
_AUDIENCE_STYLE: dict[str, str] = {
    "investor": "investor", "board": "boardroom", "executive": "boardroom",
    "operations": "operational", "general": "consulting",
}
_STYLE_FONT: dict[str, str] = {
    "boardroom": "editorial", "investor": "bold", "keynote": "bold",
    "consulting": "modern", "operational": "modern",
}
_STYLE_DESC: dict[str, str] = {
    "boardroom": "Calm · spacious · executive",
    "investor": "Bold · confident · optimistic",
    "keynote": "Cinematic · huge type · slow reveals",
    "consulting": "Structured · analytical · neutral",
    "operational": "Dense · tactical · utilitarian",
}

# Dashboard visual mode by audience.
_AUDIENCE_VMODE: dict[str, str] = {
    "investor": "cinematic", "board": "executive", "executive": "executive",
    "operations": "operational", "general": "analytical",
}
_VMODE_DESC: dict[str, str] = {
    "executive": "Spacious · calm · headline-first",
    "analytical": "Balanced working view",
    "cinematic": "Big · editorial · richly annotated",
    "operational": "Dense · monitoring · compact",
}
_DENSITY_BOOST: dict[str, float] = {"minimal": 1.2, "medium": 1.0, "detailed": 0.85}


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _accent(intent: CommunicationIntent) -> str:
    if intent.archetype and intent.archetype in _ARCHETYPE_ACCENT:
        return _ARCHETYPE_ACCENT[intent.archetype]
    return _AUDIENCE_ACCENT.get(intent.audience, "violet")


def plan_surface(intent: CommunicationIntent, plan: CommunicationPlan, metadata: Any = None) -> SurfaceDirective:
    """Choose the design language for the planned surface. Deterministic."""
    accent = _accent(intent)
    accent_hex = _ACCENT_HEX.get(accent, "#a78bfa")
    overlays = intent.tone != "operational"
    # Cinematic trim derived from the planner's storytelling intensity (centred at 0.6).
    cine = _clamp(round((plan.storytelling_intensity - 0.6) * 0.6, 2), -0.3, 0.3)

    if plan.surface == "memo":
        register = {"investor": "Investor Memo", "board": "Board Brief", "executive": "Executive Memo",
                    "operations": "Operations Brief", "general": "Executive Memo"}.get(intent.audience, "Executive Memo")
        return SurfaceDirective(
            surface="memo",
            font_preset="editorial",
            accent_grade=accent,
            accent_hex=accent_hex,
            story_overlays=False,
            design_name=register,
            layout_label="Document · narrative brief",
            rationale=[
                f"{intent.audience} → {register}",
                f"length {plan.verbosity}",
                f"accent {accent}" + (f" (from {intent.archetype.replace('_', ' ')})" if intent.archetype else ""),
            ],
        )

    if plan.surface == "dashboard":
        vmode = _AUDIENCE_VMODE.get(intent.audience, "analytical")
        if intent.tone == "analytical":
            vmode = "analytical"
        rationale = [
            f"{intent.audience} → {vmode} dashboard ({_VMODE_DESC[vmode]})",
            f"density {plan.verbosity} → {'airier' if plan.verbosity == 'minimal' else 'tighter' if plan.verbosity == 'detailed' else 'balanced'} grid",
            f"accent {accent}",
        ]
        return SurfaceDirective(
            surface="dashboard",
            visual_mode=vmode,
            density_boost=_DENSITY_BOOST.get(plan.verbosity, 1.0),
            accent_grade=accent,
            accent_hex=accent_hex,
            story_overlays=overlays,
            design_name=f"{vmode.title()} Dashboard",
            layout_label=_VMODE_DESC[vmode],
            rationale=rationale,
        )

    # Presentation
    style = _AUDIENCE_STYLE.get(intent.audience, "consulting")
    if intent.tone == "analytical":
        style = "consulting"
    elif intent.tone == "operational":
        style = "operational"
    # A high-intensity story earns the cinematic keynote register.
    if plan.storytelling_intensity >= 0.8 and intent.tone == "executive":
        style = "keynote"
    font = _STYLE_FONT.get(style, "modern")

    rationale = [
        f"{intent.audience} + {intent.tone} → {style} ({_STYLE_DESC[style]})",
        f"typography → {font}",
        f"accent {accent}" + (f" (from {intent.archetype.replace('_', ' ')})" if intent.archetype else ""),
        f"cinematic {'+' if cine >= 0 else ''}{cine}",
    ]
    return SurfaceDirective(
        surface="presentation",
        style_mode=style,
        cinematic_boost=cine,
        font_preset=font,
        accent_grade=accent,
        accent_hex=accent_hex,
        story_overlays=overlays,
        design_name=f"{intent.audience.title()} {style.title()}",
        layout_label=_STYLE_DESC[style],
        rationale=rationale,
    )
