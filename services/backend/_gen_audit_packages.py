"""Generate FRESH full packages (dashboard+presentation+memo) for the 4 audit datasets,
dumping each rendered schema to data/_audit/<dataset>_<kind>.json for inspection."""
import json, os, traceback
from data_connectors import ConnectionConfig, SourceKind
from studio_session.orchestrator import apply_message
from studio_session.store import default_store

OUT = "/app/data/_audit"
os.makedirs(OUT, exist_ok=True)

DATASETS = [
    ("chinook",   ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/chinook.db",   display_name="Chinook")),
    ("northwind", ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/northwind.db", display_name="Northwind")),
    ("superstore",ConnectionConfig(kind=SourceKind.CSV,    file_path="/app/data/superstore.csv", display_name="Superstore")),
    ("formula1",  ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/formula1.db",  display_name="Formula 1")),
]

from studio_session.orchestrator import create_session  # noqa

summary = {}
for name, cfg in DATASETS:
    try:
        session = create_session(cfg)
        reply = apply_message(session, "build the full package on the key business story")
        info = {"reply": reply.reply if hasattr(reply, "reply") else str(reply), "artifacts": []}
        for art in session.artifacts:
            schema = session.schemas.get(art.id)
            fn = f"{OUT}/{name}_{art.kind}.json"
            with open(fn, "w", encoding="utf-8") as f:
                json.dump(schema, f, indent=2, default=str)
            info["artifacts"].append({"kind": art.kind, "id": art.id, "title": art.title,
                                      "file": fn, "quarantined": bool((schema or {}).get("quarantined"))})
        summary[name] = info
        print(f"[OK] {name}: {[a['kind'] for a in info['artifacts']]}")
    except Exception as e:
        summary[name] = {"error": str(e), "trace": traceback.format_exc()}
        print(f"[FAIL] {name}: {e}")

with open(f"{OUT}/_summary.json", "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2, default=str)
print("DONE")
