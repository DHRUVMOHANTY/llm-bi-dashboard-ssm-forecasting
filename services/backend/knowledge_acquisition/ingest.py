"""
Artifact ingestion (Phase 50, input sources).

Deterministic adapters that turn an enterprise artifact into a connector-agnostic
:class:`RawSchema`. The engine is designed so new artifact kinds are *registered*, never
special-cased downstream — adding a source is adding an adapter.

Implemented (deterministic, no deps): in-memory dict, CSV export, SQL DDL, data dictionary, and a
bridge from an already-built ``SemanticModel``. Heavier sources (Power BI / Tableau metadata, Excel
workbooks, PDF reports) are declared as *future-ready* adapters that raise a clear NotImplemented —
the architecture supports them; this phase ships no OCR and no LLM parsing.
"""

from __future__ import annotations

import csv
import io
import re

from .models import RawColumn, RawSchema, RawTable

# ── deterministic type inference ─────────────────────────────────────────────
_INT = re.compile(r"^-?\d+$")
_FLOAT = re.compile(r"^-?\d+\.\d+$")
_CURRENCY = re.compile(r"^[-$₹€£]\s?-?[\d,]+(\.\d+)?$|^-?[\d,]+(\.\d+)?\s?(usd|inr|eur|gbp)$", re.I)
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}([ T]\d{2}:\d{2})?|^\d{1,2}/\d{1,2}/\d{2,4}$")
_BOOL = {"true", "false", "0", "1", "yes", "no", "y", "n"}


def infer_type(values: list[str]) -> str:
    vals = [v.strip() for v in values if v is not None and str(v).strip() != ""]
    if not vals:
        return "unknown"
    if all(_CURRENCY.match(v) for v in vals):
        return "currency"
    if all(_INT.match(v) for v in vals):
        return "int"
    if all(_INT.match(v) or _FLOAT.match(v) for v in vals):
        return "float"
    if all(_DATE.match(v) for v in vals):
        return "date"
    if all(v.lower() in _BOOL for v in vals):
        return "bool"
    return "text"


# ── adapters ─────────────────────────────────────────────────────────────────
def from_dict(spec: dict) -> RawSchema:
    """Generic in-memory artifact: ``{name, tables:[{name, columns:[{name,type,...}], primary_key,
    foreign_keys:[[col,ref_table,ref_col]]}]}``."""
    tables = []
    for t in spec.get("tables", []):
        cols = [RawColumn(name=str(c["name"]), data_type=str(c.get("type", "unknown")),
                          nullable=bool(c.get("nullable", True)),
                          sample_values=[str(v) for v in c.get("sample_values", [])],
                          description=str(c.get("description", "")))
                for c in t.get("columns", [])]
        fks = [tuple(str(x) for x in fk) for fk in t.get("foreign_keys", [])]
        tables.append(RawTable(name=str(t["name"]), columns=cols,
                               primary_key=[str(k) for k in t.get("primary_key", [])],
                               foreign_keys=fks))
    return RawSchema(source_kind="dict", tables=tables, name=str(spec.get("name", "artifact")))


def from_csv(text: str, table_name: str = "data", *, max_sample: int = 50) -> RawSchema:
    """A single CSV export → one table; column types inferred from sampled values."""
    reader = csv.reader(io.StringIO(text))
    rows = [r for r in reader if r]
    if not rows:
        return RawSchema(source_kind="csv", tables=[RawTable(name=table_name)], name=table_name)
    header, body = rows[0], rows[1:max_sample + 1]
    cols = []
    for i, name in enumerate(header):
        samples = [r[i] for r in body if i < len(r)]
        cols.append(RawColumn(name=name.strip(), data_type=infer_type(samples),
                              sample_values=samples[:5]))
    return RawSchema(source_kind="csv", tables=[RawTable(name=table_name, columns=cols)],
                     name=table_name)


_CREATE = re.compile(r"create\s+table\s+(?:if\s+not\s+exists\s+)?[\"`\[]?(\w+)[\"`\]]?\s*\((.*?)\)\s*;",
                     re.I | re.S)
_FK = re.compile(r"foreign\s+key\s*\(\s*[\"`\[]?(\w+)[\"`\]]?\s*\)\s*references\s+[\"`\[]?(\w+)[\"`\]]?"
                 r"\s*\(\s*[\"`\[]?(\w+)[\"`\]]?\s*\)", re.I)
_PK_INLINE = re.compile(r"primary\s+key", re.I)
_PK_TABLE = re.compile(r"primary\s+key\s*\(\s*(.*?)\s*\)", re.I)
_REFERENCES = re.compile(r"references\s+[\"`\[]?(\w+)[\"`\]]?\s*\(\s*[\"`\[]?(\w+)[\"`\]]?\s*\)", re.I)


def from_sql_ddl(ddl: str) -> RawSchema:
    """Parse standard ``CREATE TABLE`` statements (columns, types, PK, FK). Regex-based and
    deterministic; covers the common ANSI/SQLite/Postgres shape, not vendor exotica."""
    tables: list[RawTable] = []
    for m in _CREATE.finditer(ddl):
        tname, body = m.group(1), m.group(2)
        cols: list[RawColumn] = []
        pk: list[str] = []
        fks: list[tuple[str, str, str]] = []
        for raw_line in _split_columns(body):
            line = raw_line.strip()
            low = line.lower()
            if low.startswith("foreign key"):
                fm = _FK.search(line)
                if fm:
                    fks.append((fm.group(1), fm.group(2), fm.group(3)))
                continue
            if low.startswith("primary key"):
                pm = _PK_TABLE.search(line)
                if pm:
                    pk += [c.strip(' "`[]') for c in pm.group(1).split(",")]
                continue
            if low.startswith(("constraint", "unique", "check")):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            cname = parts[0].strip('"`[]')
            ctype = parts[1].strip('"`[],')
            if _PK_INLINE.search(line):
                pk.append(cname)
            rm = _REFERENCES.search(line)
            if rm:
                fks.append((cname, rm.group(1), rm.group(2)))
            cols.append(RawColumn(name=cname, data_type=_normalise_sql_type(ctype),
                                  nullable="not null" not in low))
        tables.append(RawTable(name=tname, columns=cols, primary_key=pk, foreign_keys=fks))
    return RawSchema(source_kind="sql_ddl", tables=tables, name="ddl")


def from_data_dictionary(spec: dict) -> RawSchema:
    """A business data dictionary: ``{table: {column: {"type":…, "description":…}}}``."""
    tables = []
    for tname, cols in spec.items():
        rcols = [RawColumn(name=str(cn), data_type=str(meta.get("type", "unknown")),
                           description=str(meta.get("description", "")))
                 for cn, meta in cols.items()]
        tables.append(RawTable(name=str(tname), columns=rcols))
    return RawSchema(source_kind="data_dictionary", tables=tables, name="data_dictionary")


def from_semantic_model(model) -> RawSchema:
    """Bridge an already-built ``SemanticModel`` (read-only) into a RawSchema, so a connected
    database can be acquired without re-introspection. Does not import at module load."""
    tables: list[RawTable] = []
    for ent in model.entities:
        cols: list[RawColumn] = []
        for meas in getattr(ent, "measures", []) or []:
            cols.append(RawColumn(name=meas.ref.column, data_type="float"))
        for dim in getattr(ent, "dimensions", []) or []:
            cols.append(RawColumn(name=dim.ref.column, data_type="text"))
        td = getattr(ent, "time_dimension", None)
        if td:
            cols.append(RawColumn(name=td.ref.column, data_type="date"))
        tables.append(RawTable(name=ent.table, columns=cols))
    return RawSchema(source_kind="semantic_model", tables=tables,
                     name=getattr(model, "name", "model"))


# ── registry + future-ready (deferred) adapters ──────────────────────────────
def _deferred(kind: str):
    def _adapter(*_a, **_k):
        raise NotImplementedError(
            f"artifact kind '{kind}' is future-ready: the acquisition architecture supports it, "
            f"but this phase ships no parser for it (no OCR, no LLM).")
    return _adapter


ADAPTERS = {
    "dict": from_dict,
    "csv": from_csv,
    "sql_ddl": from_sql_ddl,
    "data_dictionary": from_data_dictionary,
    "semantic_model": from_semantic_model,
    # future-ready — declared, intentionally not implemented this phase:
    "power_bi": _deferred("power_bi"),
    "tableau": _deferred("tableau"),
    "excel": _deferred("excel"),
    "pdf": _deferred("pdf"),
}

IMPLEMENTED_KINDS = ("dict", "csv", "sql_ddl", "data_dictionary", "semantic_model")
FUTURE_KINDS = ("power_bi", "tableau", "excel", "pdf")


def ingest(kind: str, artifact, **kwargs) -> RawSchema:
    if kind not in ADAPTERS:
        raise ValueError(f"unknown artifact kind '{kind}'; known: {sorted(ADAPTERS)}")
    return ADAPTERS[kind](artifact, **kwargs)


# ── helpers ──────────────────────────────────────────────────────────────────
def _split_columns(body: str) -> list[str]:
    """Split a CREATE TABLE body on top-level commas (ignoring commas inside parentheses)."""
    out, depth, cur = [], 0, []
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    if cur:
        out.append("".join(cur))
    return out


def _normalise_sql_type(t: str) -> str:
    t = t.lower()
    if any(k in t for k in ("int", "serial", "bigint", "smallint")):
        return "int"
    if any(k in t for k in ("numeric", "decimal", "real", "double", "float", "money")):
        return "currency" if "money" in t else "float"
    if any(k in t for k in ("date", "time", "timestamp")):
        return "date"
    if any(k in t for k in ("bool",)):
        return "bool"
    return "text"
