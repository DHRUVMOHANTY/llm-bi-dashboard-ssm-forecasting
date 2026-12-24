import json
from data_connectors import ConnectionConfig, SourceKind
from studio_session.orchestrator import create_session, apply_message

cfg = ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/chinook.db", display_name="Chinook")
session = create_session(cfg)
apply_message(session, "build the full package on the key business story")
for art in session.artifacts:
    if art.kind != "dashboard":
        continue
    sch = session.schemas.get(art.id) or {}
    print("top-level keys:", sorted(sch.keys()))
    ws = sch.get("widgets") or []
    print("num widgets:", len(ws))
    for w in ws[:6]:
        if isinstance(w, dict):
            print("  widget keys:", sorted(w.keys()))
            print("   ", {k: w.get(k) for k in ("type","title","label","value","data","computedData") if k in w})
print("memo title check:")
cfg2 = ConnectionConfig(kind=SourceKind.CSV, file_path="/app/data/superstore.csv", display_name="Superstore")
s2 = create_session(cfg2)
apply_message(s2, "build the full package on the key business story")
for art in s2.artifacts:
    if art.kind == "memo":
        sch = s2.schemas.get(art.id) or {}
        print("  SS memo title:", repr(sch.get("title")), "headline:", repr(sch.get("headline")))
print("DONE")
