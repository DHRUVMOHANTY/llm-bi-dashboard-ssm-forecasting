import time
from data_connectors import ConnectionConfig, SourceKind
from query_dashboard.builder import build_query_dashboard

DS = [
    ("Olist", ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/olist.db")),
    ("DVDRental", ConnectionConfig(kind=SourceKind.POSTGRESQL, host="host.docker.internal", port=5433,
                                   database="dvdrental", username="postgres", password="Bloodwork@2005")),
]
for name, cfg in DS:
    t = time.time()
    d = build_query_dashboard(cfg, verbosity="medium", time_grain="month")
    dt = time.time() - t
    kpis = [f"{w.get('title')}={(w.get('computedData') or {}).get('value')}"
            for w in d["widgets"] if w.get("type") == "kpi"]
    print(f"[{name}] {dt:.1f}s  KPIs: " + " | ".join(kpis))
