from data_connectors import ConnectionConfig, SourceKind
from runtime_query_engine import default_engine
from metric_intelligence import build_metric_ranking

cfg = ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/northwind.db")
b = default_engine.get_bundle(cfg)
r = build_metric_ranking(b.model, b.catalog)
print("Northwind metrics:")
for p in sorted(r.profiles, key=lambda p:-p.importance_score):
    print(f"  {p.name:24} role={p.role.value:18} tier={p.tier} score={p.importance_score} fact={p.fact_entity}")
