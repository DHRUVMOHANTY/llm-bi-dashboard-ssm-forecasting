"""
Deterministic turn classifier (Phase 21, slice 1).

Turns a user message into a :class:`StudioAction` — purely rule-based, reusing the
existing intent engine (surface/audience/archetype/density) and the semantic focus
resolver (which metrics/dimensions the message names). No LLM: identical message +
session state → identical action, so every turn is reproducible and explainable.

The classifier never decides *content* — only the action and its knobs. Generation
stays with the deterministic builders; this is the dialogue manager, not a planner.
"""

from __future__ import annotations

from communication_planner.planner import _AUDIENCE_THEME
from intent_engine import parse_communication_intent
from studio_semantic import resolve_semantic_focus

from .models import ActionKind, StudioAction

_GENERATE_WORDS = ("create", "build", "make", "generate", "show", "give", "produce",
                   "draft", "put together", "i want", "i need")
_QUESTION_STARTS = ("what", "why", "how", "which", "who", "where", "when", "is ", "are ",
                    "does", "do ", "can ", "should")
_UNDO_WORDS = ("undo", "revert", "go back", "scratch that")
_FORECAST_WORDS = ("forecast", "project", "predict", "next quarter", "next year", "future")
# Wording/tone cues — a reword request even if it contains a generate verb ("make it punchier").
_REFINE_CUES = ("punchier", "shorter", "longer", "tighter", "crisper", "snappier", "bolder",
                "reword", "rephrase", "rewrite", "simpler", "cleaner", "concise", "wording",
                "tone", "polish", "more formal", "less formal", "punchy")
_SURFACE_SWITCH_CUES = ("turn this", "turn it", "make it a", "convert", "as a ",
                        "into a", "instead")
_ADD_WORDS = ("add", "include", "also show", "put in", "append", "throw in")
_REMOVE_WORDS = ("remove", "drop", "delete", "take out", "get rid", "without", "hide", "exclude")
_ELEMENT_WORDS = ("chart", "graph", "kpi", "card", "metric", "table", "widget", "slide", "forecast")
# View an existing artifact (no regeneration).
_SWITCH_CUES = ("show me the", "show the", "open the", "view the", "go back to", "switch to",
                "bring back", "back to the", "see the", "show me my")
# Produce every surface from one plan.
_PACKAGE_CUES = ("full package", "all three", "everything", "all surfaces", "all formats",
                 "the package", "complete set", "all of them")


def classify(
    text: str,
    model,
    catalog,
    has_artifact: bool,
    current_surface: str,
    existing_surfaces: set[str] | None = None,
) -> StudioAction:
    existing_surfaces = existing_surfaces or set()
    low = f" {text.lower().strip()} "
    intent = parse_communication_intent(text)
    focus = resolve_semantic_focus(text, model, catalog)

    # Only an EXPLICITLY named surface counts — never the intent engine's default, which
    # would make every focus tweak look like a surface switch.
    explicit_surface = _detect_surface(low)
    element_type = _detect_element(low)
    has_generate = any(w in low for w in _GENERATE_WORDS)
    has_remove = any(w in low for w in _REMOVE_WORDS)
    has_add = any(w in low for w in _ADD_WORDS)
    is_question = (text.strip().endswith("?")
                   or any(low.lstrip().startswith(q) for q in _QUESTION_STARTS)) and not has_generate

    base = dict(
        surface=explicit_surface,
        focus_measures=focus.measures,
        focus_dimensions=focus.dimensions,
        time_grain=focus.time_grain,
        archetype=intent.archetype,
        verbosity=intent.density,
        theme=_AUDIENCE_THEME.get(intent.audience),
        element_type=element_type,
    )

    surfaces_mentioned = _surfaces_in(low)
    transform = any(c in low for c in ("turn ", "into ", "convert", "instead", "make it a"))
    is_package = (not is_question) and (
        any(c in low for c in _PACKAGE_CUES)
        or (len(surfaces_mentioned) >= 2 and not transform))
    is_switch = (not is_question and explicit_surface in existing_surfaces
                 and any(c in low for c in _SWITCH_CUES))

    # 0a) produce every surface from one plan
    if is_package:
        return StudioAction(kind=ActionKind.PACKAGE, **base, rationale="package — all surfaces from one plan")

    # 0b) view an existing artifact (no regeneration) — wins over the 'go back' undo cue
    if is_switch:
        return StudioAction(kind=ActionKind.SWITCH, surface=explicit_surface,
                            rationale=f"view existing {explicit_surface}")

    # 1) explicit undo
    if any(w in low for w in _UNDO_WORDS):
        return StudioAction(kind=ActionKind.UNDO, rationale="explicit undo")

    # 2) question (no artifact produced)
    if is_question:
        return StudioAction(kind=ActionKind.QUESTION, question=text.strip(),
                            focus_measures=focus.measures, focus_dimensions=focus.dimensions,
                            rationale="interrogative phrasing")

    # 3) first turn always generates
    if not has_artifact:
        return StudioAction(kind=ActionKind.GENERATE, **base, rationale="no artifact yet")

    # 4) explicit surface switch on an existing artifact
    switching = explicit_surface and (explicit_surface != current_surface
                                      or any(c in low for c in _SURFACE_SWITCH_CUES))
    if switching:
        return StudioAction(kind=ActionKind.CHANGE_SURFACE, **base,
                            rationale=f"switch surface → {explicit_surface}")

    # 5) remove an element from the current artifact
    if has_remove and (element_type or focus.measures):
        return StudioAction(kind=ActionKind.REMOVE_ELEMENT, **base, rationale="remove element")

    # 5a) add an element to the current artifact
    if has_add and (element_type or focus.measures):
        return StudioAction(kind=ActionKind.ADD_ELEMENT, **base, rationale="add element")

    # 5b) forecast intent
    if any(w in low for w in _FORECAST_WORDS):
        return StudioAction(kind=ActionKind.FORECAST, **base, rationale="forecast intent")

    # 5.5) wording/tone request — beats a stray generate verb when nothing structural is named
    if (any(c in low for c in _REFINE_CUES)
            and not focus.measures and not focus.dimensions and not explicit_surface):
        return StudioAction(kind=ActionKind.REFINE_TEXT, rationale="reword/tone cue")

    # 6) an explicit (re)generate request
    if has_generate:
        return StudioAction(kind=ActionKind.GENERATE, **base, rationale="explicit generate")

    # 7) named metrics/dimensions but no generate verb → refocus the current artifact
    if focus.measures or focus.dimensions:
        return StudioAction(kind=ActionKind.REFOCUS, **base, rationale="named focus, refine current")

    # 8) otherwise it's a wording/tone request (handled by the LLM copywriter in slice 2)
    return StudioAction(kind=ActionKind.REFINE_TEXT, rationale="no structural cue → reword")


def _surfaces_in(low: str) -> set[str]:
    """All distinct surfaces named in the message (for package detection)."""
    found: set[str] = set()
    if any(w in low for w in (" deck", "slide", "presentation", "present ", "pitch")):
        found.add("presentation")
    if any(w in low for w in (" memo", " report", " brief", "one-pager")):
        found.add("memo")
    if "dashboard" in low:
        found.add("dashboard")
    return found


def _detect_element(low: str) -> str | None:
    if "forecast" in low:
        return "forecast"
    if any(w in low for w in (" kpi", "card", " metric ")):
        return "kpi"
    if "table" in low:
        return "table"
    if "slide" in low:
        return "slide"
    if any(w in low for w in ("chart", "graph", "plot", " line", " bar")):
        return "chart"
    return None


def _detect_surface(low: str) -> str | None:
    if any(w in low for w in (" deck", "slide", "presentation", "present ", "pitch")):
        return "presentation"
    if any(w in low for w in (" memo", " report", " brief", "one-pager", "summary")):
        return "memo"
    if "dashboard" in low or "board " in low:
        return "dashboard"
    return None
