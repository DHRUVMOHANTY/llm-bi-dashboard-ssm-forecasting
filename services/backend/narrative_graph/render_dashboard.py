"""
Phase 44 — Dashboard renderer over the NarrativeGraph.

"What is happening?" — dense and exploratory: every fact, driver, risk and opportunity in the
graph becomes its own card, so the reader can scan the whole picture at once. This is the
structural OPPOSITE of the deck (which is sparse and authored) and the memo (which is prose).

This renderer reads ONLY the canonical NarrativeGraph (+ an optional PerspectiveLens) and emits
the existing dashboard schema shape (sections + widgets + layouts + executiveSummary +
leadershipDecision), so the current dashboard frontend renders it with no UI change.

Honesty rule: the graph carries qualitative facts, not raw time series, so this renderer does
NOT fabricate chart widgets. It renders the dense NARRATIVE layer (insight + KPI cards) truthfully
and leaves data charts to the live runtime, which has the series. A fact that carries a real
numeric value becomes a KPI card; everything else becomes an insight card.

The perspective lens only re-orders which cards lead and tunes the summary — never a fact.
"""
from __future__ import annotations

from .models import Direction, NarrativeGraph, Polarity

_SECTIONS = [
    ("executive_summary", "Executive Summary", "At-a-glance briefing"),
    ("signals", "What Is Happening", "Every signal in the data"),
    ("drivers", "Drivers", "What moved the numbers"),
    ("risks_opportunities", "Risks & Opportunities", "Downside to watch, upside to capture"),
    ("decision", "Decision", "The recommended action"),
]

_GRID_W = 12


def _severity(p: Polarity) -> str:
    return {Polarity.POSITIVE: "positive", Polarity.NEGATIVE: "negative",
            Polarity.NEUTRAL: "info"}[p]


def _ordered_facts(graph: NarrativeGraph, lens):
    if lens is None:
        return sorted(graph.facts, key=lambda f: -f.importance)
    weight = {e.ref_id: e.weight for e in lens.emphasis}
    return sorted(graph.facts, key=lambda f: -weight.get(f.id, f.importance))


def build_dashboard_from_graph(
    graph: NarrativeGraph,
    lens=None,
    *,
    dashboard_id: str,
    theme_id: str = "boardroom_light",
    accent: str | None = None,
) -> dict:
    """Render the graph as a dense, exploratory narrative dashboard. Pure; graph never mutated."""
    facts = _ordered_facts(graph, lens)
    widgets: list[dict] = []

    # ── Executive summary card. ──
    lead = (graph.headline or (facts[0].statement if facts else f"{graph.subject} overview"))
    lens_q = f" Viewed through a {lens.label} lens — {lens.lens_question}" if lens else ""
    widgets.append({
        "id": "exec_summary", "type": "insight", "section": "executive_summary",
        "title": graph.headline or "Executive Summary",
        "text": (graph.implications[0].statement if graph.implications else lead) + lens_q,
        "tags": [graph.archetype] if graph.archetype else [],
    })

    # ── Signals — EVERY fact as a card (dense). A fact with a real value → KPI card. ──
    for i, f in enumerate(facts):
        if f.value is not None:
            widgets.append({
                "id": f"kpi_{i}", "type": "kpi", "section": "signals",
                "title": f.metric or f.statement, "metric": f.metric, "aggregation": "SUM",
                "format": f.unit or "number", "computedData": {"value": f.value},
                "comparison": ({"type": "percentage_change", "label": "change",
                                "value": f.change_pct} if f.change_pct is not None else None),
            })
        else:
            arrow = {Direction.UP: "▲", Direction.DOWN: "▼"}.get(f.direction, "")
            widgets.append({
                "id": f"signal_{i}", "type": "insight", "section": "signals",
                "title": (f"{arrow} {f.metric}".strip() if f.metric else f.statement[:48]),
                "text": f.statement, "severity": _severity(f.polarity),
                "tags": [f.metric] if f.metric else [],
            })

    # ── Drivers — what moved the numbers. ──
    for i, d in enumerate(graph.drivers):
        # v2.0 Task 10 — a parenthetical "%" with no word attached reads identically to a growth/
        # YoY figure; this is a driver's contribution share of the metric's total change.
        contrib = f" (~{abs(d.contribution_pct):.0f}% contribution)" if d.contribution_pct is not None else ""
        widgets.append({
            "id": f"driver_{i}", "type": "insight", "section": "drivers",
            "title": d.title + contrib, "text": d.statement or d.title, "severity": "info",
            "tags": ["driver"],
        })

    # ── Risks + Opportunities side by side in one dense section. ──
    for i, r in enumerate(graph.risks):
        widgets.append({
            "id": f"risk_{i}", "type": "insight", "section": "risks_opportunities",
            "title": f"⚠ {r.title}", "text": r.statement,
            "severity": "negative", "tags": ["risk", r.severity],
        })
    for i, o in enumerate(graph.opportunities):
        widgets.append({
            "id": f"opp_{i}", "type": "insight", "section": "risks_opportunities",
            "title": f"↗ {o.title}", "text": o.statement,
            "severity": "positive", "tags": ["opportunity"],
        })

    # ── Decision banner. ──
    leadership = None
    if graph.decision is not None:
        d = graph.decision
        widgets.append({
            "id": "decision_card", "type": "insight", "section": "decision",
            "title": "Recommended action", "text": d.headline
            + (f" — {d.rationale}" if d.rationale else ""),
            "severity": "info", "tags": ["decision"],
        })
        leadership = {
            "recommendedAction": d.headline, "why": d.rationale,
            "costOfInaction": d.cost_of_inaction or "",
            "confidence": round(d.confidence * 100, 1),
            "supportingEvidence": [e.statement for e in graph.evidence[:3] if (e.statement or "").strip()],
        }

    # Only emit sections that actually have widgets (no empty cards).
    used = {w["section"] for w in widgets}
    sections = [{"id": sid, "title": t, "description": desc}
                for sid, t, desc in _SECTIONS if sid in used]

    layouts = _stack_layout(sections, widgets)

    dash = {
        "dashboardId": dashboard_id,
        "title": graph.headline or f"{graph.subject} — Dashboard",
        "description": f"{graph.subject}: what is happening right now.",
        "headline": graph.headline,
        "archetype": graph.archetype,
        "theme": {"themeId": theme_id, "accent": accent},
        "verbosity": "detailed",
        "density": "dense",
        "sections": sections,
        "widgets": widgets,
        "layouts": layouts,
        "executiveSummary": {
            "summary": (graph.implications[0].statement if graph.implications else lead),
            "headline": graph.headline,
        },
        "perspective": (lens.perspective.value if lens else None),
        "branding": {"companyName": graph.subject},
    }
    if leadership is not None:
        dash["leadershipDecision"] = leadership
    if lens is not None:
        dash["perspectiveLens"] = {
            "perspective": lens.perspective.value, "label": lens.label,
            "lensQuestion": lens.lens_question,
            "priorities": [d.value for d in lens.priorities],
        }
    return dash


def _stack_layout(sections: list[dict], widgets: list[dict]) -> list[dict]:
    """A simple stacked 12-col grid: a section header row, then its cards two-up."""
    layouts: list[dict] = []
    y = 0
    by_section: dict[str, list[dict]] = {}
    for w in widgets:
        by_section.setdefault(w["section"], []).append(w)
    for s in sections:
        layouts.append({"widgetId": f"__section_{s['id']}", "x": 0, "y": y, "w": _GRID_W, "h": 1})
        y += 1
        col = 0
        row_h = 0
        for w in by_section.get(s["id"], []):
            wide = w["id"] in ("exec_summary", "decision_card")
            ww = _GRID_W if wide else (3 if w["type"] == "kpi" else 6)
            # Insight/wide cards need h=3 to fit a title bar + up to ~4 lines of body
            # without clipping; KPI cards are lifted into the top anchor so their grid
            # height is cosmetic — keep them compact at h=2.
            h = 2 if w["type"] == "kpi" else 3
            if col + ww > _GRID_W:
                col = 0
                y += row_h
                row_h = 0
            layouts.append({"widgetId": w["id"], "x": col, "y": y, "w": ww, "h": h,
                            "minW": 3, "minH": 2})
            row_h = max(row_h, h)
            col += ww
            if col >= _GRID_W:
                col = 0
                y += row_h
                row_h = 0
        if col != 0:
            y += row_h
    return layouts
