"""Phase 43 — prove enrichment reaches the FRONTEND via the live HTTP server.

Drives a full package through POST /api/studio/session (the orchestrator path, where
ranking 43C/43D and narrative grounding 43E run), then reads each artifact back through
the SAME GET the frontend uses, and prints the domain, the served KPIs, and the served
headline. Nothing in-process — this is exactly what a user sees.
"""
import json
import urllib.request

BASE = "http://127.0.0.1:8000"

DATASETS = [
    ("Formula1",       {"kind": "sqlite", "database": "/app/data/formula1.db", "display_name": "Formula 1"}),
    ("AdventureWorks", {"kind": "sqlite", "database": "/app/data/adventureworks.db", "display_name": "AdventureWorks"}),
    ("Northwind",      {"kind": "sqlite", "database": "/app/data/northwind.db", "display_name": "Northwind"}),
    ("Chinook",        {"kind": "sqlite", "database": "/app/data/chinook.db", "display_name": "Chinook"}),
    ("DVDRental",      {"kind": "postgresql", "host": "host.docker.internal", "port": 5433,
                        "database": "dvdrental", "username": "postgres", "password": "Bloodwork@2005",
                        "display_name": "DVD Rental"}),
    ("Olist",          {"kind": "sqlite", "database": "/app/data/olist.db", "display_name": "Olist"}),
]


def post(path, body, timeout=400):
    data = json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def get(path, timeout=120):
    with urllib.request.urlopen(BASE + path, timeout=timeout) as r:
        return json.loads(r.read())


def kpi_summary(dash):
    out = []
    for w in dash.get("widgets", []):
        if w.get("type") == "kpi":
            cd = w.get("computedData") or {}
            out.append(f"{w.get('metric')}={cd.get('value')}")
    return out


for name, cfg in DATASETS:
    print(f"\n================= {name} =================")
    try:
        resp = post("/api/studio/session", {"config": cfg,
                    "message": "build the full package on the key business story"})
        arts = (resp.get("reply") or {}).get("artifacts") or resp.get("session", {}).get("artifacts", [])
        # find dashboard + presentation ids
        dash_id = pres_id = memo_id = None
        for a in arts:
            if a.get("kind") == "dashboard": dash_id = a.get("id")
            if a.get("kind") == "presentation": pres_id = a.get("id")
            if a.get("kind") == "memo": memo_id = a.get("id")
        print(f"  artifacts: {[(a.get('kind'), a.get('id')) for a in arts]}")
        if dash_id:
            dash = get(f"/api/dashboard/{dash_id}")
            enr = ((dash.get("source") or {}).get("enrichment")
                   or dash.get("enrichment") or {})
            print(f"  [GET dashboard] headline = {dash.get('headline')!r}")
            print(f"  [GET dashboard] archetype = {dash.get('archetype')!r}")
            print(f"  [GET dashboard] KPIs = {kpi_summary(dash)[:6]}")
        if pres_id:
            pres = get(f"/api/presentation/{pres_id}")
            slides = pres.get("slides") or []
            hero = next((s for s in slides if s.get("type") == "hero"), {})
            print(f"  [GET presentation] hero subtitle = {hero.get('subtitle')!r}")
    except Exception as e:
        import traceback
        print(f"  ERROR: {type(e).__name__}: {e}")
        traceback.print_exc()
print("\nDONE")
