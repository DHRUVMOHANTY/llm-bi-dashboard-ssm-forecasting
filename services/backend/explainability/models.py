"""
Unified Explainability — object model (Phase 54I).

ONE immutable, deterministic provenance object over a request's Business Context. It is the single
source of provenance: every field is *lifted* from the Business Context (via the read-only Narrative
Adapter), never generated. Nothing here scores, ranks, decides or phrases — it only exposes where the
authored knowledge came from.

When the adapter is unavailable (feature-flag off / low-confidence schema) the object is **inert**
(`available == False`) and serialises to ``{"available": False}`` — so a consumer that guards on
``available`` behaves exactly as before the layer existed.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass


@dataclass(frozen=True)
class Explainability:
    """The one provenance object shared by every consumer. Immutable; deterministic; read-only.

    Exposes exactly the fields the brief lists: Knowledge Pack, Business Unit, Domain, Concept, KPI,
    Business Rule, Executive Reasoning, Executive Decision, Relationships, Business Events, Resolution
    Method, Confidence, Lineage, Resolution Trace, Inheritance Trace."""
    available: bool
    knowledge_pack: str                       # e.g. "generic/crm"
    business_unit: str                        # e.g. "crm"
    domain: str                               # resolved domain
    resolution_method: str                    # how the domain was resolved (confidence method)
    confidence: float                         # domain resolution confidence (0..1)
    concepts: tuple[str, ...]                  # distinct concept ids behind the resolved KPIs
    kpis: tuple[dict, ...]                     # resolved KPIs (each carries its lineage)
    business_rules: tuple[dict, ...]
    executive_reasoning: tuple[dict, ...]
    executive_decisions: tuple[dict, ...]
    relationships: tuple[dict, ...]
    business_events: tuple[dict, ...]          # the authored decisions that carry a sourceEvent
    lineage_index: tuple[tuple[str, dict], ...]  # flat {objectRef -> lineage} audit map
    resolution_trace: tuple[dict, ...]
    inheritance_trace: tuple[dict, ...]

    @classmethod
    def inert(cls) -> "Explainability":
        """The byte-identical fallback: available False, everything empty."""
        return cls(
            available=False, knowledge_pack="", business_unit="", domain="",
            resolution_method="", confidence=0.0, concepts=(), kpis=(), business_rules=(),
            executive_reasoning=(), executive_decisions=(), relationships=(), business_events=(),
            lineage_index=(), resolution_trace=(), inheritance_trace=())

    def to_dict(self) -> dict:
        if not self.available:
            return {"available": False}
        return {
            "available": True,
            "source": "unified_explainability",
            "knowledgePack": self.knowledge_pack,
            "businessUnit": self.business_unit,
            "domain": self.domain,
            "resolutionMethod": self.resolution_method,
            "confidence": round(self.confidence, 4),
            "concepts": list(self.concepts),
            "kpis": [dict(k) for k in self.kpis],
            "businessRules": [dict(r) for r in self.business_rules],
            "executiveReasoning": [dict(r) for r in self.executive_reasoning],
            "executiveDecisions": [dict(d) for d in self.executive_decisions],
            "relationships": [dict(r) for r in self.relationships],
            "businessEvents": [dict(e) for e in self.business_events],
            "lineageIndex": {k: v for k, v in self.lineage_index},
            "resolutionTrace": [dict(s) for s in self.resolution_trace],
            "inheritanceTrace": [dict(i) for i in self.inheritance_trace],
        }

    def fingerprint(self) -> str:
        """Stable content hash — identical across independent builds of the same context."""
        blob = json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()
