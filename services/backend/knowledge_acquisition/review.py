"""
Human Review model (Phase 50, Part 7).

A deterministic, explainable review surface: every generated concept, KPI, relationship and
inheritance decision is exposed with its reason, confidence, evidence, source columns and
suggestions — so a business analyst understands exactly *why* each suggestion exists before
approving it. Nothing here changes anything; it only describes the draft.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import DraftPack, DraftRelationship, ReviewItem


@dataclass
class ReviewReport:
    pack: str
    items: list[ReviewItem] = field(default_factory=list)

    def by_decision(self, decision: str) -> list[ReviewItem]:
        return [i for i in self.items if i.decision == decision]

    @property
    def summary(self) -> dict:
        kinds = {}
        for i in self.items:
            kinds[i.kind] = kinds.get(i.kind, 0) + 1
        return {
            "total": len(self.items),
            "byKind": kinds,
            "resolved": sum(1 for i in self.items if i.kind == "concept" and i.confidence >= 0.75),
            "needsAttention": sum(1 for i in self.items
                                  if i.kind == "concept" and i.confidence < 0.5),
            "pending": len(self.by_decision("pending")),
        }

    def to_dict(self) -> dict:
        return {"pack": self.pack, "summary": self.summary,
                "items": [i.to_dict() for i in self.items]}


def build_review(pack: DraftPack, *, structural: list[DraftRelationship] | None = None) -> ReviewReport:
    items: list[ReviewItem] = []

    for c in pack.concepts:
        items.append(ReviewItem(
            kind="concept", target=c.id, confidence=c.confidence, reason=c.reason,
            evidence=c.evidence, source_columns=c.source_columns, suggestions=c.aliases,
            decision="pending"))

    for k in pack.kpis:
        items.append(ReviewItem(
            kind="kpi", target=k.id, confidence=k.confidence,
            reason=f"{k.reason}; direction={k.direction}", evidence=k.evidence,
            suggestions=[k.direction], decision="pending"))

    for mod in pack.inherits:
        items.append(ReviewItem(
            kind="inheritance", target=mod, confidence=1.0,
            reason="shared concepts reused from a core module (not duplicated in this unit)",
            evidence=[f"inherits {mod}"], decision="pending"))

    for r in pack.relationships:
        items.append(ReviewItem(
            kind="relationship", target=f"{r.source}->{r.target}", confidence=r.confidence,
            reason=f"business relationship ({r.type}): {r.description}", evidence=r.evidence,
            decision="pending"))

    for r in (structural or []):
        items.append(ReviewItem(
            kind="relationship", target=f"{r.source}->{r.target}", confidence=r.confidence,
            reason=f"structural (database FK): {r.description}", evidence=r.evidence,
            decision="pending"))

    return ReviewReport(pack=pack.key, items=items)
