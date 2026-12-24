"""
Presentation API — file-based registry mirroring dashboard.py.

Registry loads PresentationSchema JSON files from data/presentations/ at startup.
Generated presentations are hot-registered by api/generate.py without a restart.
"""

import copy
import json
import logging
import re
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from orchestration.transformer_client import generate_text
from schema_assembler.text_cleaner import clean_generated_text
from prompt_builder.models import PromptTaskType

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["presentations"])

# ── Registry ──────────────────────────────────────────────────────────────────

_REGISTRY: dict[str, dict[str, Any]] = {}
_PRES_DIR = Path(__file__).parent.parent / "data" / "presentations"


def _save_presentation(presentation_id: str, schema: dict[str, Any]) -> None:
    _PRES_DIR.mkdir(parents=True, exist_ok=True)
    (_PRES_DIR / f"{presentation_id}.json").write_text(
        json.dumps(schema, ensure_ascii=False, default=str), encoding="utf-8")


def _load_registry() -> None:
    if not _PRES_DIR.exists():
        return
    for path in sorted(_PRES_DIR.glob("*.json")):
        try:
            schema: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
            pid: str | None = schema.get("presentationId")
            if not pid:
                continue
            _REGISTRY[pid] = schema
            logger.info("Presentation registered: %s", pid)
        except Exception as exc:
            logger.error("Failed to load presentation %s: %s", path.name, exc)


_load_registry()


# ── Response models ───────────────────────────────────────────────────────────

class PresentationMeta(BaseModel):
    presentationId: str
    title: str
    subtitle: str | None = None
    slideCount: int
    verbosity: str | None = None


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/presentations", response_model=list[PresentationMeta])
async def list_presentations() -> list[PresentationMeta]:
    return [
        PresentationMeta(
            presentationId=s["presentationId"],
            title=s.get("title", "Untitled Presentation"),
            subtitle=s.get("subtitle"),
            slideCount=s.get("slideCount", len(s.get("slides", []))),
            verbosity=s.get("verbosity"),
        )
        for s in _REGISTRY.values()
    ]


@router.get("/presentation/{presentation_id}", response_model=dict[str, Any])
async def get_presentation(presentation_id: str) -> dict[str, Any]:
    schema = _REGISTRY.get(presentation_id)
    if schema is None:
        raise HTTPException(
            status_code=404,
            detail={"message": f"Presentation '{presentation_id}' not found."},
        )
    return schema


# ── Artifact management (Phase 25) ─────────────────────────────────────────────

class _PatchRequest(BaseModel):
    title: str


@router.delete("/presentation/{presentation_id}")
async def delete_presentation(presentation_id: str) -> dict:
    """Hard-delete: remove from registry and disk."""
    schema = _REGISTRY.pop(presentation_id, None)
    if schema is None:
        raise HTTPException(404, f"Presentation '{presentation_id}' not found")
    (_PRES_DIR / f"{presentation_id}.json").unlink(missing_ok=True)
    return {"deleted": presentation_id}


@router.patch("/presentation/{presentation_id}")
async def rename_presentation(presentation_id: str, req: _PatchRequest) -> dict:
    schema = _REGISTRY.get(presentation_id)
    if schema is None:
        raise HTTPException(404, f"Presentation '{presentation_id}' not found")
    new_title = req.title.strip()
    if not new_title:
        raise HTTPException(422, "title must not be empty")
    schema["title"] = new_title
    _save_presentation(presentation_id, schema)
    return {"presentationId": presentation_id, "title": new_title}


@router.post("/presentation/{presentation_id}/duplicate")
async def duplicate_presentation(presentation_id: str) -> dict:
    source = _REGISTRY.get(presentation_id)
    if source is None:
        raise HTTPException(404, f"Presentation '{presentation_id}' not found")
    new_id = f"pres-dup-{uuid.uuid4().hex[:8]}"
    dup = copy.deepcopy(source)
    dup["presentationId"] = new_id
    dup["title"] = f"Copy of {dup.get('title', 'Presentation')}"
    _REGISTRY[new_id] = dup
    _save_presentation(new_id, dup)
    return {"presentationId": new_id, "title": dup["title"]}


# ── Block-level AI micro-regeneration (Phase 18.5 slice 2) ──────────────────────
# Stateless text refinement: rewrite a single field's prose in a chosen register.
# Result becomes an editor override patch on the frontend — reversible, and it only
# rewrites words, never structure, so cognition is never bypassed.
#
# flan-t5-base reliably follows `summarize:` (it's trained on it) but ignores freeform
# rewrite instructions. So: LLM summarization for the "shorter/clearer" registers,
# deterministic framing for "analytical" (which needs MORE precision, not less). Every
# path falls back to a deterministic transform so a button never returns junk.

_FILLER = {
    "significantly", "substantially", "considerably", "notably", "remarkably", "various",
    "somewhat", "quite", "very", "really", "just", "actually", "basically", "essentially",
    "clearly", "strongly", "overall", "generally",
}
_SIMPLE = {
    r"\butilize\b": "use", r"\bleverage\b": "use", r"\bdemonstrate[sd]?\b": "show",
    r"\bapproximately\b": "about", r"\bsubstantial\b": "large", r"\bnumerous\b": "many",
    r"\bsubsequently\b": "then", r"\bin order to\b": "to", r"\bdue to the fact that\b": "because",
}


def _cap(s: str) -> str:
    s = s.strip()
    return s[:1].upper() + s[1:] if s else s


def _ensure_period(s: str) -> str:
    return s if not s or s[-1] in ".!?" else s + "."


def _strip_filler(text: str) -> str:
    kept = [w for w in text.split() if re.sub(r"[^a-zA-Z]", "", w).lower() not in _FILLER]
    return re.sub(r"\s{2,}", " ", " ".join(kept)).strip()


def _det_executive(t: str) -> str:
    first = re.split(r"(?<=[.!?])\s+", t.strip())[0] if t.strip() else t
    return _ensure_period(_cap(_strip_filler(first)))


def _det_simplify(t: str) -> str:
    out = re.split(r"(?<=[.!?])\s+", t.strip())[0] if t.strip() else t
    for pat, repl in _SIMPLE.items():
        out = re.sub(pat, repl, out, flags=re.IGNORECASE)
    return _ensure_period(_cap(_strip_filler(out)))


def _det_analytical(t: str) -> str:
    body = t.strip()
    if not body:
        return body
    if body.lower().startswith(("analysis", "the data", "data ")):
        return _ensure_period(_cap(body))
    return _ensure_period("Analysis indicates that " + body[0].lower() + body[1:])


def _det_rewrite(t: str) -> str:
    return _ensure_period(_cap(_strip_filler(t)))


_DET = {"executive": _det_executive, "simplify": _det_simplify, "analytical": _det_analytical, "rewrite": _det_rewrite}


async def _llm_summarize(text: str, max_new: int) -> str:
    """flan-t5's reliable capability — used for the concise/clear registers."""
    try:
        resp = await generate_text(
            task_id="refine", prompt=f"summarize: {text}",
            max_new_tokens=max_new, task_type=PromptTaskType.NARRATIVE_SUMMARY.value,
        )
        return clean_generated_text(resp.get("text", ""), PromptTaskType.NARRATIVE_SUMMARY)
    except Exception as exc:
        logger.warning("refine summarize failed: %s", exc)
        return ""


class RefineRequest(BaseModel):
    text: str
    directive: str = "rewrite"
    context: dict[str, Any] | None = None


@router.post("/presentation/refine-text", response_model=dict[str, Any])
async def refine_text(req: RefineRequest) -> dict[str, Any]:
    base = (req.text or "").strip()
    if not base:
        return {"text": "", "directive": req.directive}
    directive = req.directive if req.directive in _DET else "rewrite"

    det = _DET[directive](base)
    out = det

    # Analytical wants more precision, not a shorter summary — keep it deterministic.
    if directive in ("executive", "simplify", "rewrite"):
        llm = await _llm_summarize(base, 70 if directive == "rewrite" else 55)
        if directive == "simplify" and llm:
            llm = _det_simplify(llm)
        # Use the model only if it produced a usable, genuinely different result.
        if llm and len(llm) >= 8 and llm.lower() != base.lower():
            out = _ensure_period(_cap(llm))

    if not out or len(out) < 4:
        out = base
    return {"text": out, "directive": req.directive}

