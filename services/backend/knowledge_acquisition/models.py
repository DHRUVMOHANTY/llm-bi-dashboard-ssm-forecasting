"""
Knowledge Acquisition Engine — data contracts (Phase 50).

The engine turns a raw enterprise artifact into a *draft* knowledge pack a business analyst can
review and approve. These are plain, serialisable, deterministic contracts. Three layers:

  • raw         — what an artifact adapter extracts (tables/columns/keys), connector-agnostic
  • analyzed    — the structured semantic reading (entities/measures/dimensions), Part 1
  • draft       — the proposed knowledge (concepts/kpis/…) carrying review evidence, Parts 2-7

Nothing here imports or modifies the Enterprise Knowledge Layer; the engine is a *producer*.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# ── raw artifact layer ───────────────────────────────────────────────────────
@dataclass
class RawColumn:
    name: str
    data_type: str = "unknown"          # inferred/declared: int|float|currency|date|text|bool|id
    nullable: bool = True
    sample_values: list[str] = field(default_factory=list)
    description: str = ""                # from a data dictionary, when present


@dataclass
class RawTable:
    name: str
    columns: list[RawColumn] = field(default_factory=list)
    primary_key: list[str] = field(default_factory=list)
    foreign_keys: list[tuple[str, str, str]] = field(default_factory=list)  # (col, ref_table, ref_col)


@dataclass
class RawSchema:
    source_kind: str                    # "csv" | "sql_ddl" | "data_dictionary" | "semantic_model" | …
    tables: list[RawTable] = field(default_factory=list)
    name: str = ""

    def all_columns(self) -> list[tuple[str, RawColumn]]:
        return [(t.name, c) for t in self.tables for c in t.columns]


# ── analyzed layer (Part 1 output) ───────────────────────────────────────────
@dataclass
class AnalyzedColumn:
    table: str
    name: str
    data_type: str
    role: str                           # measure | dimension | time | identifier
    is_primary_key: bool = False
    is_foreign_key: bool = False
    fk_target: str | None = None        # "table.column"
    cardinality: int | None = None
    naming_convention: str = "unknown"  # snake_case | camelCase | PascalCase | flat
    description: str = ""

    def to_dict(self) -> dict:
        return {
            "table": self.table, "name": self.name, "dataType": self.data_type,
            "role": self.role, "isPrimaryKey": self.is_primary_key,
            "isForeignKey": self.is_foreign_key, "fkTarget": self.fk_target,
            "cardinality": self.cardinality, "namingConvention": self.naming_convention,
        }


@dataclass
class AnalyzedSchema:
    name: str
    source_kind: str
    columns: list[AnalyzedColumn] = field(default_factory=list)
    entities: list[str] = field(default_factory=list)
    structural_relationships: list[tuple[str, str, str]] = field(default_factory=list)
    # (child_table, parent_table, fk_column) — declared/ inferred FK edges

    def measures(self) -> list[AnalyzedColumn]:
        return [c for c in self.columns if c.role == "measure"]

    def dimensions(self) -> list[AnalyzedColumn]:
        return [c for c in self.columns if c.role == "dimension"]

    def times(self) -> list[AnalyzedColumn]:
        return [c for c in self.columns if c.role == "time"]

    def to_dict(self) -> dict:
        return {
            "name": self.name, "sourceKind": self.source_kind,
            "entities": self.entities,
            "columns": [c.to_dict() for c in self.columns],
            "structuralRelationships": [
                {"child": a, "parent": b, "fk": c} for a, b, c in self.structural_relationships],
        }


# ── draft layer (Parts 2-7) ──────────────────────────────────────────────────
@dataclass
class DraftConcept:
    id: str
    name: str
    entity_type: str                    # measure | dimension | time
    concept_role: str                   # a ConceptRole value (validator-safe; "other" when unknown)
    aggregation: str = "none"
    unit: str = "none"
    polarity: str = "neutral"
    importance: float = 0.5
    aliases: list[str] = field(default_factory=list)
    meaning: str = ""
    related: list[str] = field(default_factory=list)
    # ── review evidence (Part 7) ──
    confidence: float = 0.0
    method: str = "unresolved"          # ekl_alias | ekl_token | structural | unresolved
    resolved: bool = False
    reason: str = ""
    evidence: list[str] = field(default_factory=list)
    source_columns: list[str] = field(default_factory=list)

    def to_ontology(self) -> dict:
        return {
            "id": self.id, "name": self.name, "aliases": list(self.aliases),
            "meaning": self.meaning, "entity_type": self.entity_type,
            "aggregation": self.aggregation, "unit": self.unit, "polarity": self.polarity,
            "importance": round(self.importance, 2), "concept_role": self.concept_role,
            "related": list(self.related),
        }

    def to_review(self) -> dict:
        return {
            "id": self.id, "name": self.name, "conceptRole": self.concept_role,
            "method": self.method, "resolved": self.resolved,
            "confidence": round(self.confidence, 2), "reason": self.reason,
            "evidence": self.evidence, "sourceColumns": self.source_columns,
            "suggestedAliases": list(self.aliases),
        }


@dataclass
class DraftKPI:
    id: str
    name: str
    concept: str
    direction: str
    format: str = "number"
    description: str = ""
    related_dimensions: list[str] = field(default_factory=list)
    confidence: float = 0.0
    reason: str = ""
    evidence: list[str] = field(default_factory=list)

    def to_kpi(self) -> dict:
        return {
            "id": self.id, "name": self.name, "concept": self.concept,
            "direction": self.direction, "format": self.format,
            "description": self.description, "related_dimensions": list(self.related_dimensions),
        }


@dataclass
class DraftRelationship:
    source: str
    target: str
    type: str
    kind: str                           # "structural" | "business"
    description: str = ""
    confidence: float = 0.0
    evidence: list[str] = field(default_factory=list)

    def to_relationship(self) -> dict:
        return {"from": self.source, "to": self.target, "type": self.type,
                "description": self.description}


@dataclass
class DraftDimension:
    id: str
    concept: str
    label: str = ""
    hierarchy: list[str] = field(default_factory=list)
    description: str = ""

    def to_dimension(self) -> dict:
        return {"id": self.id, "concept": self.concept, "label": self.label,
                "hierarchy": list(self.hierarchy), "description": self.description}


@dataclass
class DraftPack:
    org: str
    business_unit: str
    domain: str
    label: str
    source_kind: str
    inherits: list[str] = field(default_factory=list)
    table_tokens: list[str] = field(default_factory=list)
    concepts: list[DraftConcept] = field(default_factory=list)
    kpis: list[DraftKPI] = field(default_factory=list)
    dimensions: list[DraftDimension] = field(default_factory=list)
    relationships: list[DraftRelationship] = field(default_factory=list)
    business_rules: list[dict] = field(default_factory=list)
    glossary: list[dict] = field(default_factory=list)
    narratives: dict = field(default_factory=dict)
    concept_phrases: dict = field(default_factory=dict)   # concept_id → draft narrative phrase

    @property
    def key(self) -> str:
        return f"{self.org}/{self.business_unit}"

    def to_summary(self) -> dict:
        return {
            "pack": self.key, "domain": self.domain, "sourceKind": self.source_kind,
            "inherits": self.inherits,
            "concepts": len(self.concepts), "kpis": len(self.kpis),
            "dimensions": len(self.dimensions), "relationships": len(self.relationships),
            "resolvedConcepts": sum(1 for c in self.concepts if c.resolved),
            "unresolvedConcepts": sum(1 for c in self.concepts if not c.resolved),
        }


# ── review (Part 7) & diff (Part 9) ──────────────────────────────────────────
@dataclass
class ReviewItem:
    kind: str                           # concept | kpi | relationship | inheritance
    target: str
    decision: str = "pending"           # pending | approved | rejected
    confidence: float = 0.0
    reason: str = ""
    evidence: list[str] = field(default_factory=list)
    source_columns: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "kind": self.kind, "target": self.target, "decision": self.decision,
            "confidence": round(self.confidence, 2), "reason": self.reason,
            "evidence": self.evidence, "sourceColumns": self.source_columns,
            "suggestions": self.suggestions,
        }


@dataclass
class DiffReport:
    pack: str
    added_concepts: list[str] = field(default_factory=list)
    removed_concepts: list[str] = field(default_factory=list)
    added_kpis: list[str] = field(default_factory=list)
    removed_kpis: list[str] = field(default_factory=list)
    changed_aliases: dict[str, dict] = field(default_factory=dict)
    changed_narratives: list[str] = field(default_factory=list)
    added_relationships: list[str] = field(default_factory=list)
    removed_relationships: list[str] = field(default_factory=list)

    @property
    def has_changes(self) -> bool:
        return any([self.added_concepts, self.removed_concepts, self.added_kpis,
                    self.removed_kpis, self.changed_aliases, self.changed_narratives,
                    self.added_relationships, self.removed_relationships])

    def to_dict(self) -> dict:
        return {
            "pack": self.pack,
            "addedConcepts": self.added_concepts, "removedConcepts": self.removed_concepts,
            "addedKpis": self.added_kpis, "removedKpis": self.removed_kpis,
            "changedAliases": self.changed_aliases, "changedNarratives": self.changed_narratives,
            "addedRelationships": self.added_relationships,
            "removedRelationships": self.removed_relationships,
            "hasChanges": self.has_changes,
        }
