from data_connectors import ConnectionConfig, SourceKind
from studio_session.orchestrator import create_session, apply_message

cfg = ConnectionConfig(
    kind=SourceKind.POSTGRESQL,
    host="host.docker.internal", port=5433,
    database="dvdrental", username="postgres", password="Bloodwork@2005",
    display_name="DVD Rental",
)
session = create_session(cfg)
reply = apply_message(session, "build the full package on the key business story")
print("REPLY:", getattr(reply, "reply", reply))
for art in session.artifacts:
    sch = session.schemas.get(art.id) or {}
    gv = sch.get("governanceVerdict") or {}
    ld = sch.get("leadershipDecision") or (sch.get("decisionLayer") or {}).get("leadershipDecision") or {}
    print(f"\n[{art.kind}] id={art.id}")
    print("  title:", sch.get("title"))
    print("  headline:", sch.get("headline"))
    print("  decision:", repr(ld.get("recommendedAction")), "sufficient=", ld.get("sufficient"))
    print("  governance: passed=", gv.get("passed"), "quarantined=", gv.get("quarantined"),
          "score=", gv.get("consistency_score"), "crit=", gv.get("critical_contradictions"))
    if art.kind == "dashboard":
        for w in (sch.get("widgets") or []):
            if (w.get("type") or "") == "kpi":
                cd = w.get("computedData") or {}
                print(f"    KPI {w.get('title')}: value={cd.get('value')} change={cd.get('changePercent')}")
        ins = sch.get("executiveInsights") or sch.get("insights") or []
        if ins and isinstance(ins[0], dict):
            print("    insight:", (ins[0].get("text") or ins[0].get("headline") or "")[:200])
print("\nDONE")
