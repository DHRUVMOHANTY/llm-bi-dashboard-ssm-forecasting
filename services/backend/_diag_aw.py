from data_connectors import ConnectionConfig, SourceKind
from runtime_query_engine import default_engine
from grain_intelligence import analyze_grain
from metric_intelligence import build_metric_ranking

for name, db in [("AdventureWorks","/app/data/adventureworks.db"), ("Olist","/app/data/olist.db")]:
    cfg = ConnectionConfig(kind=SourceKind.SQLITE, database=db)
    b = default_engine.get_bundle(cfg)
    m = b.model
    g = analyze_grain(m)
    print(f"\n=== {name} ===  PRIMARY FACT = {g.primary_fact}")
    for e in m.entities:
        if e.measures:
            print(f"  {e.name} ({e.table}) role={e.role} time={e.time_dimension} measures={[mm.name for mm in e.measures]}")
    r = build_metric_ranking(m, b.catalog)
    print("  TOP metrics:")
    for p in sorted(r.profiles, key=lambda p:-p.importance_score)[:6]:
        print(f"    {p.name:24} role={p.role.value:18} tier={p.tier} score={p.importance_score} fact={p.fact_entity}")
