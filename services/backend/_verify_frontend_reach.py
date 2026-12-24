"""Prove whether governance-gated output reaches the FRONTEND.

For each surface we compare THREE views of the same artifact:
  (A) in-memory session.schemas[id]  -> the gated object the gate mutated
  (B) the live serving registry       -> what HTTP GET /{kind}/{id} returns
  (C) the on-disk JSON                 -> what survives a restart / what exports read

If (B)==(A) the live frontend is gated. If (C)!=(A) the disk is STALE pre-gate.
"""
import json, os
from data_connectors import ConnectionConfig, SourceKind
from studio_session.orchestrator import create_session, apply_message

def _norm(s):
    return json.dumps(s, sort_keys=True, default=str)

# gate fingerprints: strings that ONLY the gate produces / removes
GATED_MARKERS = [
    "Insufficient evidence for a forward-looking recommendation",
    "Current Business Structure",
]
PREGATE_MARKERS = [
    "Build a new growth engine",
    "standing still",
    "Standing Still",
    "momentum",
]

DATASETS = [
    ("superstore", ConnectionConfig(kind=SourceKind.CSV, file_path="/app/data/superstore.csv", display_name="Superstore")),
    ("chinook",   ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/chinook.db", display_name="Chinook")),
]

DISK = {
    "dashboard":    "/app/data/dashboards",
    "presentation": "/app/data/presentations",
    "memo":         "/app/data/memos",
}

def id_key(kind):
    return {"dashboard": "dashboardId", "presentation": "presentationId", "memo": "memoId"}[kind]

def reg_for(kind):
    if kind == "dashboard":
        from api.dashboard import _REGISTRY; return _REGISTRY
    if kind == "presentation":
        from api.presentations import _REGISTRY; return _REGISTRY
    from api.memos import _REGISTRY; return _REGISTRY

def count(markers, text):
    return sum(text.count(m) for m in markers)

for name, cfg in DATASETS:
    print(f"\n===== {name} =====")
    session = create_session(cfg)
    apply_message(session, "build the full package on the key business story")
    for art in session.artifacts:
        kind = art.kind
        mem = session.schemas.get(art.id) or {}
        reg = reg_for(kind).get(art.id)
        disk_path = os.path.join(DISK[kind], f"{art.id}.json")
        disk = None
        if os.path.exists(disk_path):
            with open(disk_path, encoding="utf-8") as f:
                disk = json.load(f)
        mem_s = _norm(mem)
        live_gated = (reg is mem) or (reg is not None and _norm(reg) == mem_s)
        disk_same = disk is not None and _norm(disk) == mem_s
        # marker analysis on the actual served vs disk text
        mem_g, mem_p = count(GATED_MARKERS, mem_s), count(PREGATE_MARKERS, mem_s)
        disk_g = count(GATED_MARKERS, _norm(disk)) if disk else -1
        disk_p = count(PREGATE_MARKERS, _norm(disk)) if disk else -1
        print(f"  [{kind:12}] live==gated:{live_gated}  disk==gated:{disk_same}  "
              f"disk_exists:{disk is not None}")
        print(f"      in-mem markers  gated:{mem_g} pregate:{mem_p}")
        print(f"      on-disk markers gated:{disk_g} pregate:{disk_p}")
        if disk is not None and not disk_same:
            print(f"      >>> DISK STALE: served gated but disk diverges "
                  f"(disk pregate-markers={disk_p}, served pregate-markers={mem_p})")
print("\nDONE")
