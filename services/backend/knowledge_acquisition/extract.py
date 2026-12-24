"""
Concept & KPI Discovery (Phase 50, Parts 2 & 4).

For each analyzed column the engine consults the Enterprise Knowledge Layer's deterministic
resolver. A column the EKL recognises becomes a high-confidence draft concept (its role, unit,
polarity and aliases reused as *evidence*); when the concept already lives in a shared ``core/``
module the engine declares an inheritance instead of duplicating it. A column the EKL does NOT
recognise stays UNRESOLVED — role ``other`` for measures (no guessing), a conservative structural
role for dimensions/time — and is flagged for the reviewer.

KPI discovery only promotes concepts whose resolved role is a genuine headline-KPI role. Unknown
measures are never promoted to KPIs.

The EKL is used read-only, as a knowledge source — never modified.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import enterprise_knowledge as ek
from semantic_enrichment.models import KPI_CONCEPTS

from .aliases import generate_aliases
from .models import AnalyzedColumn, AnalyzedSchema, DraftConcept, DraftDimension, DraftKPI

_KPI_ROLE_VALUES = {r.value for r in KPI_CONCEPTS}
_LOCATION_HINTS = {"region", "country", "city", "state", "province", "territory", "zone",
                   "area", "district", "terminal", "plant", "site", "location", "geography"}
_FORMAT_BY_UNIT = {"currency": "currency", "percent": "percent"}


def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    return s or "concept"


def _direction(polarity: str) -> str:
    return polarity if polarity in ("higher_is_better", "lower_is_better", "neutral") else "neutral"


@dataclass
class Extraction:
    inherits: list[str] = field(default_factory=list)
    concepts: list[DraftConcept] = field(default_factory=list)
    kpis: list[DraftKPI] = field(default_factory=list)
    dimensions: list[DraftDimension] = field(default_factory=list)
    inherited_columns: list[tuple[str, str, str]] = field(default_factory=list)
    # (column, core_module, concept_id) — for the review model
    domain: str = "generic"
    label: str = "Business Performance"
    confidence: float = 0.0


def extract(analyzed: AnalyzedSchema, *, org: str = "generic") -> Extraction:
    business_cols = [c for c in analyzed.columns if c.role in ("measure", "dimension", "time")]
    names = sorted({c.name for c in business_cols})
    roles = {c.name: c.role for c in business_cols}
    tables = analyzed.entities

    profile = ek.resolve_columns(names, tables=tables, roles=roles, org=org)
    rpack = None
    if profile.resolved and profile.is_confident:
        rpack = ek.get_store().get(profile.resolved.org, profile.resolved.business_unit)
    mapping = {m.column: m for m in profile.mappings}

    out = Extraction(domain=profile.domain, label=profile.label,
                     confidence=round(profile.confidence, 2))
    inherits: set[str] = set()
    own: dict[str, DraftConcept] = {}
    inherited_cids: set[str] = set()

    for col in business_cols:
        m = mapping.get(col.name)
        concept = rpack.concepts.get(m.concept_id) if (m and m.resolved and rpack) else None

        if concept is not None and concept.source_module.startswith("core/"):
            # shared concept — declare inheritance, do NOT duplicate it in the BU
            inherits.add(concept.source_module)
            inherited_cids.add(concept.id)
            out.inherited_columns.append((f"{col.table}.{col.name}",
                                          concept.source_module, concept.id))
            _maybe_kpi(out, concept_id=concept.id, concept_name=concept.name,
                       role=concept.concept_role, polarity=concept.polarity, unit=concept.unit,
                       importance=concept.importance, source=f"{col.table}.{col.name}",
                       confidence=m.confidence, inherited=concept.source_module)
            _maybe_dim(out, concept.id, concept.name, concept.entity_type)
            continue

        if concept is not None:
            # recognised, but the matched concept is org-specific → mirror it as an OWN concept,
            # seeded from the known concept and cited as evidence.
            cid = concept.id
            dc = own.get(cid)
            if dc is None:
                dc = DraftConcept(
                    id=cid, name=concept.name, entity_type=concept.entity_type,
                    concept_role=concept.concept_role, aggregation=concept.aggregation,
                    unit=concept.unit, polarity=concept.polarity, importance=concept.importance,
                    aliases=sorted(set(concept.aliases) | set(generate_aliases(col.name))),
                    meaning=concept.meaning, resolved=True, method=f"ekl_{m.method}",
                    confidence=round(m.confidence, 2),
                    reason=f"matches known concept {profile.resolved.org}/"
                           f"{profile.resolved.business_unit}.{cid}",
                    evidence=[f"EKL {m.method} '{m.matched}' → {concept.name} "
                              f"({concept.concept_role})"])
                own[cid] = dc
            dc.source_columns.append(f"{col.table}.{col.name}")
            _maybe_kpi(out, concept_id=cid, concept_name=concept.name,
                       role=concept.concept_role, polarity=concept.polarity, unit=concept.unit,
                       importance=concept.importance, source=f"{col.table}.{col.name}",
                       confidence=m.confidence)
            _maybe_dim(out, cid, concept.name, concept.entity_type)
            continue

        # ── unresolved: create an own draft concept, no semantic guessing ──
        cid = _slug(col.name)
        while cid in own and col.name not in own[cid].source_columns:
            cid = cid + "_x"
        dc = own.get(cid)
        if dc is None:
            etype, role = _structural_role(col)
            dc = DraftConcept(
                id=cid, name=col.name.replace("_", " ").title(), entity_type=etype,
                concept_role=role, aggregation=_agg_for(col, etype),
                unit=_unit_for(col), polarity="neutral", importance=0.4,
                aliases=generate_aliases(col.name), meaning="",
                resolved=False, method="unresolved" if role == "other" else "structural",
                confidence=0.2 if role == "other" else 0.45,
                reason=("not recognised by existing knowledge — needs a business definition"
                        if role == "other" else
                        f"structural role inferred from type '{col.data_type}'"),
                evidence=[f"column {col.table}.{col.name} ({col.data_type}, {col.role})"])
            own[cid] = dc
        dc.source_columns.append(f"{col.table}.{col.name}")
        if dc.entity_type == "dimension":
            _maybe_dim(out, cid, dc.name, "dimension")

    out.inherits = sorted(inherits)
    out.concepts = [own[k] for k in sorted(own)]
    # drop dimensions that ended up referencing nothing real
    out.dimensions = _dedup_dims(out.dimensions, {c.id for c in out.concepts} | inherited_cids)
    out.kpis = _dedup_kpis(out.kpis)
    return out


def _structural_role(col: AnalyzedColumn) -> tuple[str, str]:
    if col.role == "time":
        return "time", "timestamp"
    if col.role == "measure":
        return "measure", "other"                 # unknown measure — no guessing
    name = col.name.lower()
    if any(h in name for h in _LOCATION_HINTS):
        return "dimension", "location"
    return "dimension", "category"


def _agg_for(col: AnalyzedColumn, etype: str) -> str:
    return "sum" if etype == "measure" else "none"


def _unit_for(col: AnalyzedColumn) -> str:
    return {"currency": "currency", "float": "none", "int": "count"}.get(col.data_type, "none")


def _maybe_kpi(out: Extraction, *, concept_id, concept_name, role, polarity, unit, importance,
               source, confidence, inherited: str | None = None) -> None:
    if role not in _KPI_ROLE_VALUES:
        return
    out.kpis.append(DraftKPI(
        id=concept_id, name=concept_name, concept=concept_id,
        direction=_direction(polarity), format=_FORMAT_BY_UNIT.get(unit, "number"),
        description=f"Headline KPI derived from {source}.",
        confidence=round(confidence, 2),
        reason=(f"inherited core KPI ({inherited})" if inherited
                else "recognised headline-KPI concept"),
        evidence=[f"{source} → {role}"]))


def _maybe_dim(out: Extraction, concept_id: str, name: str, entity_type: str) -> None:
    if entity_type != "dimension":
        return
    out.dimensions.append(DraftDimension(id=concept_id, concept=concept_id, label=name,
                                          hierarchy=[concept_id]))


def _dedup_kpis(kpis: list[DraftKPI]) -> list[DraftKPI]:
    seen: dict[str, DraftKPI] = {}
    for k in kpis:
        if k.concept not in seen:
            seen[k.concept] = k
    return [seen[k] for k in sorted(seen)]


def _dedup_dims(dims: list[DraftDimension], valid_ids: set[str]) -> list[DraftDimension]:
    seen: dict[str, DraftDimension] = {}
    for d in dims:
        if d.concept in valid_ids and d.concept not in seen:
            seen[d.concept] = d
    return [seen[k] for k in sorted(seen)]
