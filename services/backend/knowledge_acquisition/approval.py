"""
Approval Pipeline (Phase 50, Part 8).

    draft ─▶ validate ─▶ review ─▶ approve ─▶ publish ─▶ Enterprise Knowledge Layer

The pipeline NEVER bypasses the EKL validator and NEVER publishes automatically — ``approve`` and
``publish`` are explicit, separate calls. A draft can only be approved if it validates with zero
errors. Rejected concepts are recorded in the review history (``_review.json``) and never auto-
deleted. Publishing copies the approved pack into a destination tree (e.g. the live knowledge root),
where the normal loader/gate decides to serve it.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from enterprise_knowledge.checks import errors, validate_pack
from enterprise_knowledge.loader import KnowledgeStore


@dataclass
class ApprovalResult:
    pack: str
    validated: bool
    errors: list[str] = field(default_factory=list)
    status: str = "draft"
    published_to: str | None = None

    def to_dict(self) -> dict:
        return {"pack": self.pack, "validated": self.validated, "errors": self.errors,
                "status": self.status, "publishedTo": self.published_to}


def _load_pack(root: Path, org: str, bu: str):
    """Load a single pack from a staging tree WITHOUT the runtime gate (so a draft is visible)."""
    store = KnowledgeStore(root=root, gate=False).load()
    return store, store.get(org, bu)


def validate_draft(root: Path | str, org: str, bu: str) -> ApprovalResult:
    root = Path(root)
    store, pack = _load_pack(root, org, bu)
    if pack is None:
        return ApprovalResult(pack=f"{org}/{bu}", validated=False,
                              errors=[f"draft {org}/{bu} not found under {root}"])
    issues = validate_pack(pack, set(store.core_modules()))
    errs = [str(i) for i in errors(issues)]
    return ApprovalResult(pack=pack.key, validated=not errs, errors=errs, status="draft")


def set_decisions(root: Path | str, org: str, bu: str, decisions: dict[str, str]) -> dict:
    """Record per-item approve/reject decisions into the review history. Rejected items are KEPT
    (no deletion) with ``decision='rejected'`` so the history is complete and auditable."""
    root = Path(root)
    review_path = root / "organizations" / org / bu / "_review.json"
    review = json.loads(review_path.read_text(encoding="utf-8"))
    for item in review.get("items", []):
        d = decisions.get(item["target"])
        if d in ("approved", "rejected"):
            item["decision"] = d
    review_path.write_text(json.dumps(review, indent=2, ensure_ascii=False) + "\n",
                           encoding="utf-8")
    return review


def approve(root: Path | str, org: str, bu: str, *, approved_by: str = "analyst") -> ApprovalResult:
    """Promote a validated draft to ``status = approved`` (in place, still in the staging tree).
    Refuses if the draft does not validate. Does not publish — that is a separate step."""
    root = Path(root)
    res = validate_draft(root, org, bu)
    if not res.validated:
        return res
    meta_path = root / "organizations" / org / bu / "_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["status"] = "approved"
    meta["approved_by"] = approved_by
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    res.status = "approved"
    return res


def publish(root: Path | str, org: str, bu: str, dest_root: Path | str) -> ApprovalResult:
    """Copy an APPROVED pack from the staging tree into ``dest_root`` (e.g. the live knowledge
    root). The live loader/gate then decides to serve it. Refuses unless status == approved."""
    root, dest_root = Path(root), Path(dest_root)
    store, pack = _load_pack(root, org, bu)
    if pack is None:
        return ApprovalResult(pack=f"{org}/{bu}", validated=False,
                              errors=["draft not found"])
    meta = json.loads((root / "organizations" / org / bu / "_meta.json").read_text(encoding="utf-8"))
    if meta.get("status") != "approved":
        return ApprovalResult(pack=pack.key, validated=True,
                              errors=["pack is not approved; call approve() first"],
                              status=meta.get("status", "draft"))
    src = root / "organizations" / org / bu
    dst = dest_root / "organizations" / org / bu
    dst.mkdir(parents=True, exist_ok=True)
    # ensure the destination org manifest exists
    dest_manifest = dest_root / "organizations" / org / "_organization.json"
    src_manifest = root / "organizations" / org / "_organization.json"
    if not dest_manifest.is_file() and src_manifest.is_file():
        dest_manifest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_manifest, dest_manifest)
    for f in src.glob("*.json"):
        shutil.copy2(f, dst / f.name)
    return ApprovalResult(pack=pack.key, validated=True, status="approved",
                          published_to=str(dst))
