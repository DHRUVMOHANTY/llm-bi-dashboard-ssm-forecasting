"""Extract the USER-VISIBLE rendered content of each surface for a blind audit."""
import json
from data_connectors import ConnectionConfig, SourceKind
from studio_session.orchestrator import create_session, apply_message

DATASETS = [
    ("chinook",   ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/chinook.db", display_name="Chinook")),
    ("northwind", ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/northwind.db", display_name="Northwind")),
    ("superstore",ConnectionConfig(kind=SourceKind.CSV, file_path="/app/data/superstore.csv", display_name="Superstore")),
]

def kpis(sch):
    out = []
    for w in (sch.get("widgets") or []):
        if (w.get("type") or "").lower() in ("kpi", "kpicard", "metric") or w.get("kind") == "kpi":
            out.append(f"{w.get('title') or w.get('label')}={w.get('value')}{(' '+str(w.get('delta'))) if w.get('delta') else ''}")
    # semantic dashboards put KPIs under sections/widgets differently
    for sec in (sch.get("sections") or []):
        for w in (sec.get("widgets") or []):
            if (w.get("type") or "").lower() in ("kpi", "kpicard", "metric"):
                out.append(f"{w.get('title') or w.get('label')}={w.get('value')}")
    return out[:12]

def insights(sch):
    out = []
    for k in ("insights", "executiveSummary", "keyInsights"):
        v = sch.get(k)
        if isinstance(v, list):
            for it in v[:8]:
                if isinstance(it, dict):
                    out.append(it.get("text") or it.get("title") or it.get("headline") or str(it)[:140])
                else:
                    out.append(str(it)[:140])
        elif isinstance(v, dict):
            out.append(v.get("summary") or v.get("text") or "")
    return [o for o in out if o][:10]

for name, cfg in DATASETS:
    print("\n" + "="*70)
    print(name.upper())
    print("="*70)
    session = create_session(cfg)
    apply_message(session, "build the full package on the key business story")
    for art in session.artifacts:
        sch = session.schemas.get(art.id) or {}
        print(f"\n----- {art.kind.upper()} -----")
        print("  title:", sch.get("title"))
        print("  headline:", sch.get("headline"))
        ld = sch.get("leadershipDecision") or (sch.get("decisionLayer") or {}).get("leadershipDecision") or {}
        print("  decision:", repr(ld.get("recommendedAction")), "sufficient=", ld.get("sufficient"),
              "conf=", ld.get("confidence"))
        gv = sch.get("governanceVerdict") or {}
        print("  governance: passed=", gv.get("passed"), "score=", gv.get("consistency_score"),
              "crit=", gv.get("critical_contradictions"), "quarantined=", gv.get("quarantined"))
        if art.kind == "dashboard":
            print("  KPIs:", kpis(sch))
            ins = insights(sch)
            if ins:
                print("  insights:")
                for i in ins: print("    -", i)
            rej = (sch.get("validation") or {}).get("rejected")
            if rej: print("  rejected:", rej[:6])
        if art.kind == "presentation":
            print("  subtitle:", sch.get("subtitle"))
            for i, s in enumerate(sch.get("slides") or []):
                if isinstance(s, dict):
                    print(f"    slide[{i}] {s.get('type')}: {s.get('title')!r} / {s.get('subtitle')!r}")
        if art.kind == "memo":
            for s in (sch.get("sections") or []):
                if isinstance(s, dict):
                    p0 = (s.get("paragraphs") or [""])[0]
                    print(f"    § {s.get('title')!r}: {str(p0)[:110]!r}")
print("\nDONE")
