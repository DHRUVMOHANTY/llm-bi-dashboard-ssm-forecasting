"""
Task 2 — Column Resolution Audit (v1.1).

For every sample dataset, runs each of its real columns through the existing, unmodified
resolver (``enterprise_knowledge.explain.explain_columns`` — Phase 53's own explainability layer,
built for exactly this purpose: "for a column we expose the deterministic retrieval path taken").
Classifies each column into one of three buckets using the resolver's OWN gates
(``enterprise_knowledge.confidence.TAU_HIGH``/``TAU_EMBED``) — no new threshold invented here:

    Resolved            confidence >= TAU_HIGH (0.75)  — the column reaches the parser today.
    Partially Resolved   a candidate concept exists with similarity >= TAU_EMBED (0.55) but the
                         composed confidence doesn't clear TAU_HIGH — the resolver SAW a plausible
                         match and rejected it; usually an alias-coverage gap (Task 3's evidence).
    Unresolved           no candidate reaches even the embedding floor — either a genuinely
                         unmapped concept, or a structural/identifier column with no business
                         concept to map to (never a defect to "fix" by force).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from enterprise_knowledge.confidence import TAU_EMBED, TAU_HIGH
from enterprise_knowledge.explain import explain_columns


@dataclass
class ColumnVerdict:
    dataset: str
    column: str
    status: str                    # "resolved" | "partial" | "unresolved"
    closest_concept: str | None
    closest_concept_name: str | None
    confidence: float
    similarity: float | None
    reason: str


@dataclass
class DatasetResolution:
    dataset: str
    domain: str | None
    domain_confidence: float | None
    knowledge_pack: str | None
    verdicts: list = field(default_factory=list)   # list[ColumnVerdict]
    error: str | None = None

    @property
    def resolved_count(self) -> int:
        return sum(1 for v in self.verdicts if v.status == "resolved")

    @property
    def partial_count(self) -> int:
        return sum(1 for v in self.verdicts if v.status == "partial")

    @property
    def unresolved_count(self) -> int:
        return sum(1 for v in self.verdicts if v.status == "unresolved")

    @property
    def total(self) -> int:
        return len(self.verdicts)

    @property
    def resolved_pct(self) -> float:
        return round(100.0 * self.resolved_count / self.total, 1) if self.total else 0.0


def _reason_for(col: dict) -> str:
    if col["resolved"]:
        return f"{col['resolutionPath']} match at confidence {col['confidence']:.2f}"
    if col["winningConcept"] and col["confidence"] >= TAU_EMBED:
        return (f"closest candidate '{col['winningConcept']}' via {col['resolutionPath']} at "
                f"confidence {col['confidence']:.2f} (< {TAU_HIGH} gate) — likely an alias gap")
    if col["topK"]:
        top = col["topK"][0]
        return (f"best embedding candidate '{top['concept']}' at similarity "
                f"{top['similarity']:.2f} (< {TAU_EMBED} floor) — too weak to propose")
    return "no candidate concept found in any resolved-org pack"


def audit_dataset(name: str, columns: list[str], tables: list[str] | None = None,
                  org: str = "generic") -> DatasetResolution:
    """Run the real resolver against a dataset's real column list. Never fatal."""
    try:
        result = explain_columns(columns, org=org, tables=tables or [])
    except Exception as e:
        return DatasetResolution(dataset=name, domain=None, domain_confidence=None,
                                 knowledge_pack=None, error=f"{type(e).__name__}: {e}")
    if not result.get("resolved"):
        return DatasetResolution(dataset=name, domain=None, domain_confidence=None,
                                 knowledge_pack=None,
                                 error=result.get("reason", "no knowledge pack resolved"))
    pack_key = f"{result['org']}/{result['businessUnit']}"
    verdicts = []
    for col in result["columns"]:
        if col["resolved"]:
            status = "resolved"
        elif col["confidence"] >= TAU_EMBED or (col["similarity"] or 0) >= TAU_EMBED:
            status = "partial"
        else:
            status = "unresolved"
        verdicts.append(ColumnVerdict(
            dataset=name, column=col["column"], status=status,
            closest_concept=col["winningConcept"] or (col["topK"][0]["concept"] if col["topK"] else None),
            closest_concept_name=col["winningName"] or (col["topK"][0]["name"] if col["topK"] else None),
            confidence=round(col["confidence"], 4),
            similarity=col["similarity"],
            reason=_reason_for(col),
        ))
    return DatasetResolution(
        dataset=name, domain=result["domain"], domain_confidence=result["domainConfidence"],
        knowledge_pack=pack_key, verdicts=verdicts)


def dataset_columns(cfg):
    """The real measure+dimension column list for a ConnectionConfig, and its entity/table names —
    same extraction ``qa_engine.runner.run_full`` already uses."""
    from runtime_query_engine import default_engine
    eng = default_engine.get_bundle(cfg)
    model = eng.model
    columns = [m.name for m in model.all_measures()] + [d.name for d in model.all_dimensions()]
    tables = [e.name for e in model.entities]
    return columns, tables
