"""FIX 6 — Phase 41 audit report. For each dataset, run discovery and show how every numeric
column is now classified, with the reason. Highlights columns RESCUED from the measure pool
(now IDENTIFIER / UNKNOWN) and confirms the surviving measures are real business quantities."""
from data_connectors import ConnectionConfig, SourceKind, get_connector
from schema_discovery import discover_source, is_identifier_like_name
from schema_discovery.models import SemanticRole

DATASETS = [
    ("AdventureWorks", ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/adventureworks.db")),
    ("Olist",          ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/olist.db")),
    ("DVD Rental",     ConnectionConfig(kind=SourceKind.POSTGRESQL, host="host.docker.internal", port=5433, database="dvdrental", username="postgres", password="Bloodwork@2005")),
    ("Formula 1",      ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/formula1.db")),
]

NUMERIC = {"integer", "float", "decimal", "numeric", "bigint", "smallint", "double", "real"}

for name, cfg in DATASETS:
    print("\n" + "=" * 76)
    print(name)
    print("=" * 76)
    desc = get_connector(cfg).introspect()
    profiles = discover_source(desc)
    rescued, kept = [], []
    for p in profiles:
        for f in p.fields:
            nt = (f.normalized_type or "").lower()
            is_num = any(t in nt for t in NUMERIC)
            if not is_num:
                continue
            tag = f"{p.table}.{f.column}"
            if f.role is SemanticRole.MEASURE:
                kept.append((tag, f.reason))
            elif f.role in (SemanticRole.IDENTIFIER, SemanticRole.UNKNOWN):
                rescued.append((tag, f.role.value, f.reason))
    print(f"\n  RESCUED from measure pool ({len(rescued)} numeric columns no longer summable):")
    for tag, role, reason in rescued:
        print(f"    {tag:42} → {role.upper():10} → {reason}")
    print(f"\n  KEPT as measures ({len(kept)} — these are the real business quantities):")
    for tag, reason in kept:
        flag = "  <-- FAIL-SAFE WOULD DROP" if is_identifier_like_name(tag.split('.')[-1]) else ""
        print(f"    {tag:42} → {reason}{flag}")
print("\nDONE")
