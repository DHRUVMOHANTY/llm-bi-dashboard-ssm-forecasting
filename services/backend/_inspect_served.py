"""Inspect the LIVE served (gated in-memory) content for real defects — the audit material."""
import json, re
from data_connectors import ConnectionConfig, SourceKind
from studio_session.orchestrator import create_session, apply_message

PHRASES = ["build a new growth engine", "standing still", "momentum", "growth engine",
           "insufficient evidence", "current business structure"]

def walk_strings(node, path=""):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from walk_strings(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk_strings(v, f"{path}[{i}]")
    elif isinstance(node, str):
        yield path, node

def report(name, cfg):
    print(f"\n===== {name} (LIVE served / gated) =====")
    session = create_session(cfg)
    apply_message(session, "build the full package on the key business story")
    for art in session.artifacts:
        sch = session.schemas.get(art.id) or {}
        print(f"\n--- {art.kind} ---")
        ld = sch.get("leadershipDecision") or {}
        cd = sch.get("canonicalDecision") or {}
        print(f"  leadershipDecision.recommendedAction: {ld.get('recommendedAction')!r} sufficient={ld.get('sufficient')}")
        print(f"  canonicalDecision.action: {cd.get('action')!r}")
        print(f"  headline: {sch.get('headline')!r}")
        hits = []
        for p, txt in walk_strings(sch):
            low = txt.lower()
            for ph in PHRASES:
                if ph in low:
                    hits.append((ph, p, txt[:120]))
        # only show the pre-gate-suspect phrases
        sus = [h for h in hits if h[0] in ("build a new growth engine", "standing still", "momentum", "growth engine")]
        if sus:
            print(f"  SUSPECT trend phrases ({len(sus)}):")
            for ph, p, t in sus[:12]:
                print(f"    [{ph}] {p}: {t!r}")
        else:
            print("  no suspect trend phrases")

report("superstore", ConnectionConfig(kind=SourceKind.CSV, file_path="/app/data/superstore.csv", display_name="Superstore"))
print("\nDONE")
