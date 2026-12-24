"""Generate FRESH full packages for the generalization audit + dump user-visible content."""
import json, traceback
from data_connectors import ConnectionConfig, SourceKind
from studio_session.orchestrator import create_session, apply_message

DATASETS = [
    ("adventureworks", ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/adventureworks.db", display_name="AdventureWorks")),
    ("olist",          ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/olist.db", display_name="Olist Ecommerce")),
    ("dvdrental",      ConnectionConfig(kind=SourceKind.POSTGRESQL, host="host.docker.internal", port=5433, database="dvdrental", username="postgres", password="Bloodwork@2005", display_name="DVD Rental")),
    ("formula1",       ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/formula1.db", display_name="Formula 1")),
]

def kpis(sch):
    out = []
    for w in (sch.get("widgets") or []):
        if (w.get("type") or "") == "kpi":
            cd = w.get("computedData") or {}
            out.append(f"{w.get('title')}={cd.get('value')} (chg {cd.get('changePercent')})")
    return out

def first_insight(sch):
    for w in (sch.get("widgets") or []):
        if (w.get("type") or "") == "insight":
            return w.get("text")
    return None

for name, cfg in DATASETS:
    print("\n" + "#"*78)
    print("#", name.upper())
    print("#"*78)
    try:
        session = create_session(cfg)
        apply_message(session, "build the full package on the key business story")
        for art in session.artifacts:
            sch = session.schemas.get(art.id) or {}
            gv = sch.get("governanceVerdict") or {}
            ld = sch.get("leadershipDecision") or (sch.get("decisionLayer") or {}).get("leadershipDecision") or {}
            print(f"\n--- {art.kind.upper()} (id={art.id}) ---")
            print("  title:", sch.get("title"))
            print("  headline:", sch.get("headline"))
            print("  decision:", repr(ld.get("recommendedAction")), "| sufficient=", ld.get("sufficient"), "| conf=", ld.get("confidence"))
            print("  governance: passed=", gv.get("passed"), "quarantined=", gv.get("quarantined"))
            if art.kind == "dashboard":
                for k in kpis(sch): print("    KPI:", k)
                ins = first_insight(sch)
                if ins: print("    INSIGHT:", ins[:280])
            if art.kind == "presentation":
                print("  subtitle:", sch.get("subtitle"))
                for i, s in enumerate(sch.get("slides") or []):
                    if isinstance(s, dict):
                        print(f"    slide[{i}] {s.get('type')}: {s.get('title')!r} / {s.get('subtitle')!r}")
            if art.kind == "memo":
                for s in (sch.get("sections") or []):
                    if isinstance(s, dict):
                        p0 = (s.get("paragraphs") or [""])
                        p0 = p0[0] if p0 else ""
                        print(f"    § {s.get('title')!r}: {str(p0)[:130]!r}")
    except Exception as e:
        print("  FAILED:", type(e).__name__, e)
        traceback.print_exc()
print("\nDONE")
