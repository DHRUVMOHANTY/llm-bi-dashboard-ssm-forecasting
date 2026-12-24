"""
Phase 46-WIRE — make the LIVE deck obey the StoryPlan.

The deck's slides already carry the canonical figures (built by the governed pipeline). What they
lack is a persuasive ORDER: some decks open with the decision before any evidence. This module lets
the StoryPlan — composed from the canonical NarrativeGraph + Thesis — own the deck's order and tag
each slide with its narrative role.

NUMBER-SAFE BY CONSTRUCTION: it only re-orders existing slides and adds string tags + a `storyPlan`
block. It never edits a slide's content, never adds a figure, never recomputes anything — so the
dashboard, memo, and presentation stay numerically identical. Deterministic (stable sort) and
idempotent (re-running yields the same order).
"""
from __future__ import annotations

from narrative_graph.models import Direction, NarrativeGraph

from .models import Archetype, Role, StoryPlan

# Never make a focal hero number out of a metric the governance gate scrubs from exec surfaces.
_VANITY = ("record count", "milliseconds", "millisecond", "uuid", "guid", "surrogate")

# A focal SITUATION number must describe CURRENT state — a projection belongs in the appendix.
_PROJECTION = ("project", "forecast", "expected", "will ", "is set to", "anticipat")

# Verbs that separate a metric subject from its movement, so a clean label can be lifted from a
# statement that carries no explicit metric name ("Revenue grew 18% to $1.4M" → "Revenue").
_VERB_SPLIT = (" is ", " are ", " was ", " were ", " grew ", " rose ", " fell ", " held ",
               " declined ", " increased ", " decreased ", " remained ", " slipped ", " climbed ",
               " surged ", " dropped ", " stands ", " sits ", " reached ", " hit ", " account",
               " up ", " down ")


def _is_projection(statement: str) -> bool:
    low = (statement or "").lower()
    return any(w in low for w in _PROJECTION)


def _derive_label(statement: str) -> str:
    """Lift the metric subject from the head of a governed statement (before its verb). Clean, and
    capped so a runaway sentence can't become a label."""
    low = statement.lower()
    cut = min((low.find(v) for v in _VERB_SPLIT if low.find(v) > 0), default=-1)
    head = (statement[:cut] if cut > 0 else statement).strip(" .,—–-")
    words = head.split()
    return " ".join(words[:4]) if 0 < len(words) <= 6 else (" ".join(words[:4]) if words else "")

# The persuasive arc, as ranks. Slides sort into this order; ties keep their original sequence.
_ROLE_RANK: dict[Role, int] = {
    Role.OPENING: 0, Role.SITUATION: 1, Role.COMPLICATION: 2, Role.EVIDENCE: 3,
    Role.OPPORTUNITY: 4, Role.DECISION: 5, Role.ACTION: 6, Role.APPENDIX: 7, Role.CLOSE: 8,
}

# Slide `type` → narrative role. The deck's existing vocabulary, mapped onto the arc.
_TYPE_ROLE: dict[str, Role] = {
    "hero": Role.OPENING,
    "stat": Role.SITUATION, "kpi": Role.SITUATION,
    "risk": Role.COMPLICATION,
    "chart": Role.EVIDENCE, "insight": Role.EVIDENCE, "comparison": Role.EVIDENCE,
    "quote": Role.EVIDENCE, "narrative": Role.EVIDENCE,
    "opportunity": Role.OPPORTUNITY,
    "decision": Role.DECISION, "decisionRecommendation": Role.DECISION,
    "decisionEvidence": Role.DECISION,
    "outcomeScenarios": Role.ACTION, "recommendation": Role.ACTION,
    "executionRoadmap": Role.ACTION, "timeline": Role.ACTION, "roadmap": Role.ACTION,
    "forecast": Role.APPENDIX, "appendix": Role.APPENDIX,
    "summary": Role.CLOSE, "close": Role.CLOSE,
}

# Section dividers are role-less by type; their id encodes which act they open.
_SECTION_ID_ROLE: tuple[tuple[str, Role], ...] = (
    ("situation", Role.SITUATION), ("working", Role.SITUATION),
    ("complication", Role.COMPLICATION), ("failing", Role.COMPLICATION), ("risk", Role.COMPLICATION),
    ("evidence", Role.EVIDENCE),
    ("opportunit", Role.OPPORTUNITY),
    ("decision", Role.DECISION),
    ("resolution", Role.ACTION), ("recovery", Role.ACTION), ("path", Role.ACTION),
    ("roadmap", Role.ACTION), ("action", Role.ACTION),
    ("close", Role.CLOSE), ("summary", Role.CLOSE),
)


def _role_of(slide: dict, fallback: Role = Role.EVIDENCE) -> Role:
    t = (slide.get("type") or "").strip()
    if t in ("section", "sectionDivider", "divider"):
        sid = (slide.get("id") or "").lower() + " " + (slide.get("title") or "").lower()
        for kw, role in _SECTION_ID_ROLE:
            if kw in sid:
                return role
        return fallback
    return _TYPE_ROLE.get(t, fallback)


def build_focal_stat(graph: NarrativeGraph, plan: StoryPlan) -> dict | None:
    """Phase 46F — a dedicated Big Number slide for the deck's single most load-bearing figure, so
    the deck has one unmistakable focal moment (most package decks jump KPIs→charts with none).

    Built from the StoryPlan's SITUATION (big_number) beat + its governed source fact, so `value`
    and `context` are canonical text — the same figure shown on the dashboard/memo, never recomputed.
    Returns None when there is no clean, non-vanity headline figure."""
    beat = next((b for b in plan.beats
                 if b.role is Role.SITUATION and b.archetype is Archetype.BIG_NUMBER and b.focus), None)
    if beat is None:
        return None
    fact = next((f for f in graph.facts if f.id in beat.node_ids), None)
    # A focal SITUATION number must be CURRENT state, never a projection shown as if it were today.
    if _is_projection(beat.headline) or (fact is not None and _is_projection(fact.statement)):
        return None
    # Prefer the governed metric name; else lift a clean subject from the statement head.
    label = ((fact.metric if fact and fact.metric else "") or "").strip() or _derive_label(beat.headline)
    if not label:
        return None
    blob = f"{label} {beat.headline} {beat.focus}".lower()
    if any(v in blob for v in _VANITY):
        return None

    trend = "neutral"
    if fact is not None:
        trend = {Direction.UP: "up", Direction.DOWN: "down"}.get(fact.direction, "neutral")
    slide: dict = {
        "id": "slide_focal_stat", "type": "stat", "layout": "spotlight", "emphasis": "hero",
        "label": label, "value": beat.focus, "trend": trend,
        "context": beat.headline if beat.headline != beat.focus else None,
        "storyRole": Role.SITUATION.value,
    }
    if fact is not None and fact.change_pct is not None:
        slide["change"] = round(float(fact.change_pct), 1)
    return {k: v for k, v in slide.items() if v is not None}


def inject_focal_beats(pres_schema: dict, graph: NarrativeGraph, plan: StoryPlan) -> list[str]:
    """Add the bespoke persuasive beats the deck lacks — today, the focal Big Number. Idempotent:
    never adds a second stat slide. Number-safe: the slide restates a governed figure, none is
    computed. apply_story_plan() then orders it into the SITUATION position. Never raises."""
    slides = pres_schema.get("slides")
    if not isinstance(slides, list) or not slides:
        return []
    if any(isinstance(s, dict) and s.get("type") == "stat" for s in slides):
        return []  # the deck already has a focal number — don't duplicate
    stat = build_focal_stat(graph, plan)
    if stat is None:
        return []
    # Insert after the hero so it reads early even before the ordering pass.
    hero_at = next((i for i, s in enumerate(slides)
                    if isinstance(s, dict) and s.get("type") == "hero"), -1)
    slides.insert(hero_at + 1, stat)
    pres_schema["slides"] = slides
    pres_schema["slideCount"] = len(slides)
    return [f"+big_number ({stat['value']})"]


def _break_type_runs(slides: list[dict]) -> list[dict]:
    """Phase 46E — story rhythm: a deck shouldn't show two visually-identical slides in a row. After
    the arc sort, break a run of the same slide `type` by swapping in a later slide of the SAME
    narrative role but a different type — so the persuasive arc (role order) is preserved while the
    deck breathes. Pure reordering of the same slides (number-safe). Greedy, deterministic."""
    out = list(slides)
    for i in range(1, len(out)):
        if out[i].get("type") != out[i - 1].get("type"):
            continue
        role = out[i].get("storyRole")
        prev_type = out[i - 1].get("type")
        swap = next((j for j in range(i + 1, len(out))
                     if out[j].get("storyRole") == role
                     and out[j].get("type") not in (out[i].get("type"), prev_type)), None)
        if swap is not None:
            out[i], out[swap] = out[swap], out[i]
    return out


def apply_story_plan(pres_schema: dict, plan: StoryPlan) -> list[str]:
    """Re-order a live deck's slides into the StoryPlan's persuasive arc and tag each with its
    narrative role. Stamps `storyPlan` (the canonical arc) on the schema. Returns change notes;
    never raises into the caller. No-op when there is nothing to order."""
    slides = pres_schema.get("slides")
    if not isinstance(slides, list) or len(slides) < 3:
        return []

    # Tag every slide with the role it plays, then stable-sort by the arc. Stable sort keeps the
    # original order within a role, so chart_0 stays before chart_1 and a divider stays with its act.
    indexed = list(enumerate(s for s in slides if isinstance(s, dict)))
    if len(indexed) != len(slides):
        return []  # non-dict slide present — don't risk reordering
    for _, s in indexed:
        s["storyRole"] = _role_of(s).value

    before = [s.get("id") for _, s in indexed]
    ordered = sorted(indexed, key=lambda it: (_ROLE_RANK.get(Role(it[1]["storyRole"]), 3), it[0]))
    new_slides = _break_type_runs([s for _, s in ordered])
    after = [s.get("id") for s in new_slides]

    pres_schema["slides"] = new_slides
    pres_schema["slideCount"] = len(new_slides)
    pres_schema["storyPlan"] = plan.to_dict()
    pres_schema["storyArc"] = [b.role.value for b in plan.beats]

    if before == after:
        return ["storyPlan stamped (order already persuasive)"]
    return [f"reordered deck into persuasive arc ({len(new_slides)} slides)"]
