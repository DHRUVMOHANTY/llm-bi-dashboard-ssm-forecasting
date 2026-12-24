"""
Grounded text refiner (Phase 21, slice 2).

Rewrites the *prose* of the current artifact — title, subtitle, summary — in response
to a wording/tone request, then re-persists it. The LLM is a copywriter on a leash:
it sees the facts and the current text, returns one slot's prose, and that prose is
validated (number guard) before it ships. Structure, layout, and every figure stay
exactly as the deterministic builders produced them.

If the transformer is offline or its output is rejected, the original text is kept —
so refinement is always safe and the studio degrades to deterministic behaviour.
"""

from __future__ import annotations

from semantic_cognition_adapter import derive_findings
from studio_overrides import OpKind, OverrideOp, effective_schema, persist_effective

from .models import GroundingContract, RefineResult, SlotDiff
from .transformer import generate_prose
from .validate import validate_refinement

# Wording cue → a flan-t5-friendly style directive.
_STYLES: list[tuple[tuple[str, ...], str]] = [
    (("punchier", "punchy", "snappier", "bolder", "catchy"), "punchy and attention-grabbing"),
    (("shorter", "tighter", "concise", "trim", "crisper"), "short and crisp"),
    (("formal", "executive", "exec", "board", "professional"), "formal and executive"),
    (("simpler", "cleaner", "plain", "clear"), "clear and simple"),
    (("longer", "detailed", "expand"), "richer and more descriptive"),
]

# Per-surface refinable slots: (schema_key, human_label, max_words).
_SLOTS: dict[str, list[tuple[str, str, int]]] = {
    "dashboard":    [("title", "title", 10), ("description", "summary", 26)],
    "presentation": [("title", "title", 10), ("subtitle", "subtitle", 14)],
    "memo":         [("title", "title", 10), ("subtitle", "subtitle", 22)],
}


def refine_current(session, artifact, instruction: str) -> RefineResult:
    """Reword the current artifact's prose per ``instruction`` by appending set_text
    overrides (never mutating the base); re-persist the effective schema if changed."""
    eff = effective_schema(session, artifact)
    if eff is None:
        return RefineResult(ok=False, message="I can't find that artifact to edit.")

    style = _style_for(instruction)
    facts = _grounding(session)
    diffs: list[SlotDiff] = []
    model_used: str | None = None
    new_ops: list[OverrideOp] = []

    for key, label, max_words in _SLOTS.get(artifact.kind, []):
        original = eff.get(key)
        if not original or not isinstance(original, str):
            continue
        contract = GroundingContract(kind=artifact.kind, slot=label, current_text=original,
                                     style=style, facts=facts, max_words=max_words)
        out = generate_prose(_prompt(contract), max_new_tokens=44)
        if out is None:
            continue
        text, model = out
        cleaned = validate_refinement(text, original, facts, max_words)
        if cleaned and cleaned.lower() != original.lower():
            diffs.append(SlotDiff(slot=label, before=original, after=cleaned))
            new_ops.append(OverrideOp(kind=OpKind.SET_TEXT, path=key, value=cleaned,
                                      label=f"reword {label}"))
            model_used = model

    if not diffs:
        return RefineResult(ok=False, model=model_used,
                            message="Couldn't improve the wording just now (copywriter offline or "
                                    "the rewrite didn't pass the fact check) — original kept.")

    session.overrides.setdefault(artifact.id, []).extend(new_ops)
    persist_effective(session, artifact)
    slots = ", ".join(d.slot for d in diffs)
    return RefineResult(ok=True, diffs=diffs, model=model_used,
                        message=f"Reworded the {slots} to be {style}.")


# ── helpers ──────────────────────────────────────────────────────────────────────

def _style_for(instruction: str) -> str:
    low = instruction.lower()
    for cues, phrase in _STYLES:
        if any(c in low for c in cues):
            return phrase
    return "clearer and more engaging"


def _grounding(session) -> str:
    try:
        fb = derive_findings(session.config)
        tops = "; ".join(f.title for f in fb.findings[:2])
    except Exception:
        tops = ""
    measures = ", ".join(session.working_plan.focus_measures or session.measures[:3])
    return f"Metrics: {measures}. {tops}".strip()


def _prompt(c: GroundingContract) -> str:
    return (
        f"Rewrite this {c.kind} {c.slot} to be {c.style}. "
        f"Keep it truthful, under {c.max_words} words, and do not add any numbers. "
        f"Context: {c.facts} "
        f"{c.slot.capitalize()}: \"{c.current_text}\". "
        f"New {c.slot}:"
    )


def _repersist(kind: str, schema: dict) -> None:
    if kind == "dashboard":
        from api.generate import _persist_and_register
        _persist_and_register(schema)
    elif kind == "presentation":
        from api.generate import _persist_and_register_presentation
        _persist_and_register_presentation(schema)
    elif kind == "memo":
        from api.studio import _persist_and_register_memo
        _persist_and_register_memo(schema)
