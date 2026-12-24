"""
Schema Analyzer (Phase 50, Part 1).

Deterministic structural reading of a :class:`RawSchema`: assigns each column a business role
(measure / dimension / time / identifier), records keys, cardinality and naming convention, and
extracts entities + structural (FK) relationships. Produces an :class:`AnalyzedSchema`.

This is the engine's *own* structured model — it deliberately does NOT call or modify the platform
Semantic Parser, so the acquisition engine stays a self-contained producer.
"""

from __future__ import annotations

import re

from .models import AnalyzedColumn, AnalyzedSchema, RawSchema, RawTable

_ID_NAME = re.compile(r"(^id$|_id$|_key$|^key$|_code$|^code$|_no$|_uuid$|^uuid$|^guid$|_pk$)", re.I)
_TIME_NAME = re.compile(
    r"(date|datetime|timestamp|_at$|_ts$|year|quarter|month|week|day|period|fiscal)", re.I)
_NUMERIC = {"int", "float", "currency"}


def _naming_convention(name: str) -> str:
    if "_" in name:
        return "snake_case"
    if "-" in name:
        return "kebab-case"
    if re.search(r"[a-z][A-Z]", name):
        return "PascalCase" if name[:1].isupper() else "camelCase"
    if name and name[:1].isupper():
        return "PascalCase"
    return "flat"


def _role(col, table: RawTable, fk_cols: set[str]) -> str:
    name, dtype = col.name, col.data_type
    if col.name in table.primary_key or name in fk_cols or _ID_NAME.search(name):
        return "identifier"
    if dtype == "date" or _TIME_NAME.search(name):
        return "time"
    if dtype in _NUMERIC:
        return "measure"
    if dtype == "bool":
        return "dimension"
    return "dimension"   # text / unknown default to dimension (a label / category)


def analyze(raw: RawSchema) -> AnalyzedSchema:
    columns: list[AnalyzedColumn] = []
    structural: list[tuple[str, str, str]] = []

    for table in raw.tables:
        fk_map = {col: (rt, rc) for (col, rt, rc) in table.foreign_keys}
        fk_cols = set(fk_map)
        for col in table.columns:
            role = _role(col, table, fk_cols)
            fk_target = None
            if col.name in fk_map:
                rt, rc = fk_map[col.name]
                fk_target = f"{rt}.{rc}"
            cardinality = len({v for v in col.sample_values if v != ""}) or None
            columns.append(AnalyzedColumn(
                table=table.name, name=col.name, data_type=col.data_type, role=role,
                is_primary_key=col.name in table.primary_key,
                is_foreign_key=col.name in fk_cols, fk_target=fk_target,
                cardinality=cardinality, naming_convention=_naming_convention(col.name),
                description=col.description))
        for (col, rt, rc) in table.foreign_keys:
            structural.append((table.name, rt, col))

    return AnalyzedSchema(
        name=raw.name, source_kind=raw.source_kind, columns=columns,
        entities=[t.name for t in raw.tables], structural_relationships=structural)
