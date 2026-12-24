from data_connectors import ConnectionConfig, SourceKind, get_connector

cfg = ConnectionConfig(
    kind=SourceKind.POSTGRESQL,
    host="host.docker.internal", port=5433,
    database="dvdrental", username="postgres", password="Bloodwork@2005",
    display_name="DVD Rental",
)
try:
    conn = get_connector(cfg)
    meta = conn.introspect()
    print("CONNECT OK — tables:", len(meta.tables))
    for t in meta.tables[:8]:
        print(f"  {t.schema_name}.{t.name} ({t.kind}) rows={t.row_count}")
except Exception as e:
    import traceback
    print("CONNECT FAILED:", type(e).__name__, e)
    traceback.print_exc()
