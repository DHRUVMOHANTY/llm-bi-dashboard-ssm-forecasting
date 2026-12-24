from data_connectors import ConnectionConfig, SourceKind
from runtime_query_engine import default_engine

cfg = ConnectionConfig(kind=SourceKind.POSTGRESQL, host="host.docker.internal", port=5433,
                       database="dvdrental", username="postgres", password="Bloodwork@2005")
m = default_engine.get_bundle(cfg).model
for e in m.entities:
    calc = [mm for mm in e.measures if getattr(mm, "is_calculated", False) or mm.name in ("Revenue","Cost","Profit","Margin %")]
    if calc:
        print(f"ENTITY {e.name} ({e.table}) role={e.role} time={e.time_dimension.name if e.time_dimension else None}")
        for mm in calc:
            print(f"   {mm.name:12} expr={mm.row_expr if mm.row_expr else mm.expression} ref={mm.ref.table if mm.ref else None}.{mm.ref.column if mm.ref else None}")
