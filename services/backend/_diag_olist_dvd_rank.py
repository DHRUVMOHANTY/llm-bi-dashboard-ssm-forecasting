from data_connectors import ConnectionConfig, SourceKind
from runtime_query_engine import default_engine
from metric_intelligence import build_metric_ranking
from dashboard_intelligence.section_planner import plan_kpis
from dashboard_intelligence.intent import parse_dashboard_intent

DS = [
    ("Olist", ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/olist.db")),
    ("DVDRental", ConnectionConfig(kind=SourceKind.POSTGRESQL, host="host.docker.internal", port=5433,
                                   database="dvdrental", username="postgres", password="Bloodwork@2005")),
]
for name, cfg in DS:
    b = default_engine.get_bundle(cfg)
    r = build_metric_ranking(b.model, b.catalog)
    intent = parse_dashboard_intent("business performance overview")
    kpis = plan_kpis(b.model, b.catalog, r, intent, limit=6)
    print(f"\n=== {name} ===")
    print("  KPI ROW (headline-first):", kpis)
    print("  top ranked:")
    for p in sorted(r.profiles, key=lambda p:-p.importance_score)[:5]:
        print(f"    {p.name:22} role={p.role.value:18} tier={p.tier} score={p.importance_score}")
