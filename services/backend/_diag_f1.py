from data_connectors import ConnectionConfig, SourceKind
from runtime_query_engine import default_engine
from metric_intelligence import build_metric_ranking

cfg = ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/formula1.db")
bundle = default_engine.get_bundle(cfg)
model = bundle.model
print("PRIMARY FACT / entities with measures:")
for e in model.entities:
    if e.measures:
        print(f"  {e.name} ({e.table}) role={e.role} measures={[m.name for m in e.measures]}")
r = build_metric_ranking(model, bundle.catalog)
print("\nRANKED metrics (top 12):")
for p in r.profiles[:12]:
    print(f"  {p.name:22} role={p.role.value:18} tier={p.tier} score={p.importance_score:.1f} headline_cand={p.headline_candidate}")
