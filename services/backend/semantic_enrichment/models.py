"""
Semantic enrichment contracts (Phase 43).

Where the rest of the pipeline understands the schema **structurally** (this column is
an additive currency measure, that table is the primary fact), this layer adds a thin
**conceptual** reading on top: *what the schema means* — that the additive currency
measure is Revenue, that the low-cardinality dimension is an order Status, that the
whole dataset is an ecommerce marketplace rather than a sports league.

It NEVER replaces the deterministic pipeline. It produces a :class:`DomainProfile` that
is attached to the model as plain serialisable metadata and *read* (never required) by
metric ranking and narrative grounding. Absent or low-confidence enrichment changes
nothing — the structural pipeline stands on its own.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class ConceptRole(str, Enum):
    """The business meaning of a column, inferred from name + structural semantics.

    Deliberately domain-neutral: a `REVENUE` column means the same thing whether the
    domain is retail or rentals. Domain detection (43A) is a separate, higher layer that
    *reasons over* these concepts.
    """
    REVENUE = "revenue"          # money in (sales, GMV, amount, turnover)
    COST = "cost"                # money out (cogs, expense, freight, spend)
    PROFIT = "profit"            # revenue − cost (currency)
    MARGIN = "margin"            # profitability ratio (percent)
    PRICE = "price"              # per-unit money (unit price, rate, list price)
    QUANTITY = "quantity"        # countable units moved (qty, units, volume)
    DISCOUNT = "discount"        # price reduction
    RATING = "rating"            # quality/satisfaction score (review, stars)
    PERFORMANCE = "performance"  # competitive outcome (points, wins, goals, position)
    INVENTORY = "inventory"      # stock level / snapshot (on hand, reorder, balance)
    TENURE = "tenure"            # duration / age / elapsed time
    # Phase 44 — domain concepts the revenue-centric set didn't cover.
    RETENTION = "retention"      # tenure-as-loyalty signal (subscription tenure, lifetime)
    OUTCOME = "outcome"          # binary/categorical result (churn, conversion, readmission)
    UTILIZATION = "utilization"  # capacity used vs available (occupancy, load factor, OEE)
    THROUGHPUT = "throughput"    # volume processed per period (shipments, units produced)
    DEMOGRAPHIC = "demographic"  # population attribute (age, bmi, smoker, dependents)
    STATUS = "status"            # lifecycle state (status, stage, type — low cardinality)
    CATEGORY = "category"        # classification (category, genre, segment, class)
    LOCATION = "location"        # geography (country, region, city, territory)
    ENTITY_NAME = "entity_name"  # human-readable label (name, title, description)
    TIMESTAMP = "timestamp"      # event date/time
    IDENTIFIER = "identifier"    # key/code (rarely reaches here — already filtered upstream)
    OTHER = "other"


# Concepts that are legitimate *headline KPIs* (used by the domain KPI library).
KPI_CONCEPTS = {
    ConceptRole.REVENUE, ConceptRole.PROFIT, ConceptRole.MARGIN, ConceptRole.QUANTITY,
    ConceptRole.PERFORMANCE, ConceptRole.RATING,
    # Phase 44 — domain headline metrics for non-revenue domains.
    ConceptRole.RETENTION, ConceptRole.UTILIZATION, ConceptRole.THROUGHPUT,
}


@dataclass
class ColumnAnnotation:
    """One column's conceptual reading."""
    entity: str
    table: str
    column: str
    field_kind: str              # "measure" | "dimension" | "time"
    concept: ConceptRole
    confidence: float            # 0–1
    evidence: str = ""
    measure_name: str | None = None   # the business measure name, when field_kind == measure

    def to_dict(self) -> dict:
        return {
            "entity": self.entity, "table": self.table, "column": self.column,
            "fieldKind": self.field_kind, "concept": self.concept.value,
            "confidence": round(self.confidence, 2), "evidence": self.evidence,
            "measureName": self.measure_name,
        }


@dataclass
class DomainProfile:
    """The dataset's inferred business domain + the conceptual annotations behind it.

    Attached to the SemanticModel (as ``model.enrichment``, a plain dict via
    :meth:`to_dict`) so every downstream consumer can read it without importing this
    package or recomputing anything.
    """
    domain: str                              # "ecommerce" | "rentals" | "sports" | … | "generic"
    label: str                               # display label ("E-commerce Marketplace")
    confidence: float                        # 0–1
    signals: list[str] = field(default_factory=list)        # why this domain
    kpi_concepts: list[str] = field(default_factory=list)   # preferred KPI concepts, best first
    actor_terms: list[str] = field(default_factory=list)    # domain nouns ("drivers", "races")
    subject_singular: str = "the business"
    subject_plural: str = "operations"
    metric_noun: str = "performance"         # what the headline metric represents
    annotations: list[ColumnAnnotation] = field(default_factory=list)
    alternatives: list[tuple[str, float]] = field(default_factory=list)  # (domain, score)

    @property
    def is_confident(self) -> bool:
        return self.confidence >= 0.45 and self.domain != "generic"

    def measure_concepts(self) -> dict[str, str]:
        """measure name → concept value, for O(1) lookup in ranking."""
        return {a.measure_name: a.concept.value
                for a in self.annotations
                if a.field_kind == "measure" and a.measure_name}

    def to_dict(self) -> dict:
        return {
            "domain": self.domain,
            "label": self.label,
            "confidence": round(self.confidence, 2),
            "isConfident": self.is_confident,
            "signals": self.signals,
            "kpiConcepts": self.kpi_concepts,
            "actorTerms": self.actor_terms,
            "subjectSingular": self.subject_singular,
            "subjectPlural": self.subject_plural,
            "metricNoun": self.metric_noun,
            "measureConcepts": self.measure_concepts(),
            "annotations": [a.to_dict() for a in self.annotations],
            "alternatives": [{"domain": d, "score": round(s, 2)} for d, s in self.alternatives],
        }
