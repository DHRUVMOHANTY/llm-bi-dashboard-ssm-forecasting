"""
SurfaceDirective — the design language the studio chooses for a generated surface.

Gamma/Canva-style "the AI designed it for you": from audience × archetype × tone we pick a
complete visual register (style/visual mode, cinematic intensity, storytelling overlays,
typography, accent). The ids match the FRONTEND design-store vocabularies so the studio can
apply the directive directly — the generated surface opens already styled to the intent.

Deterministic + bounded. Only the fields for the chosen surface are populated.
"""
from __future__ import annotations

from pydantic import BaseModel, Field


class SurfaceDirective(BaseModel):
    surface: str                              # presentation | dashboard

    # ── Presentation register (usePresentationControls) ──
    style_mode: str | None = None             # boardroom | investor | keynote | consulting | operational
    cinematic_boost: float = 0.0              # -0.3 .. 0.3 (trim on top of the style mode)
    font_preset: str | None = None            # modern | editorial | bold | geometric | refined
    accent_grade: str | None = None           # aurora | emerald | violet | azure | amber | rose | gold

    # ── Dashboard register (useDashboardControls) ──
    visual_mode: str | None = None            # executive | analytical | cinematic | operational
    density_boost: float = 1.0                # 0.6 tight .. 1.6 airy

    # ── Shared ──
    story_overlays: bool = True               # editorial chart overlays (peak/trend/focus)
    design_name: str = ""                     # e.g. "Investor Keynote" — for the studio preview
    layout_label: str = ""                    # human descriptor of the register
    accent_hex: str = "#a78bfa"               # resolved swatch colour for the preview
    rationale: list[str] = Field(default_factory=list)
