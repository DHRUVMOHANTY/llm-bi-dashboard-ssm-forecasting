import asyncio, json
from data_connectors.models import ConnectionConfig, SourceKind
from query_dashboard import build_query_dashboard
from query_dashboard.forecast_enrich import forecasts_for

DATA = "/app/data"

for name, cfg in [
    ("Northwind", ConnectionConfig(kind=SourceKind.SQLITE, database=f"{DATA}/northwind.db", display_name="northwind")),
    ("Chinook", ConnectionConfig(kind=SourceKind.SQLITE, database=f"{DATA}/chinook.db", display_name="chinook")),
]:
    forecasts = asyncio.run(forecasts_for(cfg))
    schema = build_query_dashboard(cfg, forecasts=forecasts)
    kpi_titles = [w.get("title") for w in schema.get("widgets", []) if w.get("type") == "kpi"]
    print(f"=== {name} ===")
    print("KPI/forecast tile titles:", kpi_titles)
    record_count_present = any("record count" in (t or "").lower() for t in kpi_titles)
    print("Record Count present as a tile:", record_count_present)
