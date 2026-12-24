"""Phase 43 enrichment diagnostic across all datasets."""
from data_connectors import ConnectionConfig, SourceKind
from runtime_query_engine import default_engine
from metric_intelligence import build_metric_ranking

DATASETS = [
    ("Formula1",      ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/formula1.db")),
    ("AdventureWorks",ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/adventureworks.db")),
    ("Olist",         ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/olist.db")),
    ("Northwind",     ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/northwind.db")),
    ("Chinook",       ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/chinook.db")),
    ("DVDRental",     ConnectionConfig(kind=SourceKind.POSTGRESQL, host="host.docker.internal",
                                       port=5433, database="dvdrental", username="postgres",
                                       password="Bloodwork@2005")),
]

for name, cfg in DATASETS:
    try:
        b = default_engine.get_bundle(cfg)
        m = b.model
        enr = m.enrichment or {}
        print(f"\n========== {name} ==========")
        print(f"  DOMAIN = {enr.get('domain')} ({enr.get('label')})  conf={enr.get('confidence')}  "
              f"confident={enr.get('isConfident')}")
        print(f"  signals: {enr.get('signals')}")
        print(f"  kpiConcepts: {enr.get('kpiConcepts')}  actors: {enr.get('actorTerms')}  "
              f"metricNoun: {enr.get('metricNoun')}")
        print(f"  alternatives: {enr.get('alternatives')}")
        r = build_metric_ranking(m, b.catalog)
        top = sorted(r.profiles, key=lambda p: -p.importance_score)[:6]
        print("  TOP metrics (score):")
        mc = enr.get("measureConcepts", {})
        for p in top:
            print(f"     {p.name:24} role={p.role.value:16} tier={p.tier} score={p.importance_score:6.1f} "
                  f"concept={mc.get(p.name)}")
    except Exception as e:
        print(f"\n========== {name} ==========  ERROR: {e}")
