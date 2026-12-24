"""
Phase 37.5 — Evidence Graph · models.

A typed lineage graph that answers the one question the platform could not yet answer:
"why should I believe this recommendation?" Every conclusion (finding → driver → risk →
forecast → opportunity → recommendation → decision) becomes a node, and the way they justify
one another becomes a typed edge.

This is TRACEABILITY ONLY. It consumes the already-computed DecisionPackage / EntityRootCause /
NarrativeAuthority / bundle and links them. It creates no finding, no risk, no forecast and no
recommendation of its own — and, per the honesty rules, it builds NO chain when there is no
evidence (an insufficient decision yields a decision node and an honest "insufficient evidence"
verdict, never an invented lineage).
"""
from __future__ import annotations

from dataclasses import dataclass, field

# node types (37.5.2)
FINDING = "finding"
DRIVER = "driver"
RISK = "risk"
FORECAST = "forecast"
OPPORTUNITY = "opportunity"
DECISION = "decision"
RECOMMENDATION = "recommendation"
CONFIDENCE = "confidence"
CONFIDENCE_SOURCE = "confidence_source"

# edge relationships (37.5.2)
SUPPORTS = "supports"
DERIVED_FROM = "derived_from"
CONTRIBUTES_TO = "contributes_to"
CONTRADICTS = "contradicts"


@dataclass
class EvidenceNode:
    id: str
    type: str
    title: str
    description: str = ""
    confidence: float | None = None      # 0–1 where the source carries one, else None
    source: str = ""                     # provenance tag (e.g. "stasis", "cost_of_inaction")

    def to_dict(self) -> dict:
        return {"id": self.id, "type": self.type, "title": self.title,
                "description": self.description,
                "confidence": (round(self.confidence, 2) if self.confidence is not None else None),
                "source": self.source}


@dataclass
class EvidenceEdge:
    source: str                          # node id
    target: str                          # node id
    relationship: str                    # supports | derived_from | contributes_to | contradicts

    def to_dict(self) -> dict:
        return {"source": self.source, "target": self.target, "relationship": self.relationship}


@dataclass
class EvidenceChain:
    """The linear spine (37.5.6): finding → driver → risk → forecast → decision.
    Each slot is a node id or None when that layer is genuinely absent (never fabricated)."""
    finding: str | None = None
    driver: str | None = None
    risk: str | None = None
    forecast: str | None = None
    opportunity: str | None = None
    decision: str | None = None

    def ordered(self) -> list[str]:
        return [n for n in (self.finding, self.driver, self.opportunity, self.risk,
                            self.forecast, self.decision) if n]

    def to_dict(self) -> dict:
        return {"finding": self.finding, "driver": self.driver, "risk": self.risk,
                "forecast": self.forecast, "opportunity": self.opportunity,
                "decision": self.decision, "order": self.ordered()}


@dataclass
class EvidenceGraph:
    nodes: list[EvidenceNode] = field(default_factory=list)
    edges: list[EvidenceEdge] = field(default_factory=list)
    chain: EvidenceChain = field(default_factory=EvidenceChain)
    sufficient: bool = True
    note: str = ""                       # honest verdict when not sufficient
    traceability_score: int | None = None   # set by scoring.py

    # ── construction helpers ────────────────────────────────────────────────────────
    def add_node(self, node: EvidenceNode) -> str:
        if not any(n.id == node.id for n in self.nodes):
            self.nodes.append(node)
        return node.id

    def add_edge(self, source: str, target: str, relationship: str) -> None:
        if source and target and not any(
                e.source == source and e.target == target and e.relationship == relationship
                for e in self.edges):
            self.edges.append(EvidenceEdge(source, target, relationship))

    # ── queries ──────────────────────────────────────────────────────────────────────
    def node(self, node_id: str) -> EvidenceNode | None:
        return next((n for n in self.nodes if n.id == node_id), None)

    def incoming(self, node_id: str) -> list[EvidenceEdge]:
        return [e for e in self.edges if e.target == node_id]

    def nodes_of(self, type_: str) -> list[EvidenceNode]:
        return [n for n in self.nodes if n.type == type_]

    def recommendation_node(self) -> EvidenceNode | None:
        recs = self.nodes_of(RECOMMENDATION)
        return recs[0] if recs else None

    def supporting_nodes(self, node_id: str) -> list[EvidenceNode]:
        """The nodes that support / contribute to a target (its direct evidence)."""
        ids = [e.source for e in self.incoming(node_id)
               if e.relationship in (SUPPORTS, CONTRIBUTES_TO)]
        return [n for n in self.nodes if n.id in ids]

    def evidence_count(self) -> int:
        rec = self.recommendation_node()
        if rec is None:
            return 0
        # count distinct supporting evidence nodes that are not the confidence machinery
        return len([n for n in self.supporting_nodes(rec.id)
                    if n.type not in (CONFIDENCE, CONFIDENCE_SOURCE)])

    def to_dict(self) -> dict:
        return {
            "nodes": [n.to_dict() for n in self.nodes],
            "edges": [e.to_dict() for e in self.edges],
            "chain": self.chain.to_dict(),
            "sufficient": self.sufficient,
            "note": self.note,
            "evidenceCount": self.evidence_count(),
            "traceabilityScore": self.traceability_score,
        }
