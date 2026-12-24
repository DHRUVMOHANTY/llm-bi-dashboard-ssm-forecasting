import json, os, sys
from datetime import datetime, timezone
sys.path.insert(0, "/app")
from golden_set import GOLDEN_SET
from analytics_evaluation.dashboard_loader import scan_registry
from analytics_evaluation.dashboard_parser import parse_dashboard

files = {f.file_name: f for f in scan_registry()}

out = []
for domain, fname in GOLDEN_SET:
    raw = files.get(fname)
    if raw is None:
        out.append(f"### MISSING FILE: {fname} (expected domain {domain})\n")
        continue
    dash = parse_dashboard(raw)
    mtime = raw.mtime
    lines = []
    lines.append(f"=" * 100)
    lines.append(f"FILE: {fname}   DOMAIN(auto): {domain}   MTIME: {mtime}")
    lines.append(f"HEADLINE: {dash.headline!r}")
    lines.append(f"EXEC SUMMARY: {dash.executive_summary[:400]!r}")
    lines.append(f"KPIS ({len(dash.kpis)}):")
    for k in dash.kpis:
        lines.append(f"  - {k.metric!r} format={k.format} value={k.value} change_pct={k.change_pct}")
    lines.append(f"DRIVERS ({len(dash.drivers)}):")
    for d in dash.drivers:
        lines.append(f"  - metric={d.metric!r} contrib_pct={d.contribution_pct} conf={d.confidence} evidence={d.evidence[:200]!r}")
    lines.append(f"RISKS ({len(dash.risks)}):")
    for r in dash.risks:
        lines.append(f"  - metric={r.metric!r} severity={r.severity} conf={r.confidence} evidence={list(r.evidence)}")
    lines.append(f"RECOMMENDATIONS ({len(dash.recommendations)}):")
    for rec in dash.recommendations:
        lines.append(f"  - title={rec.title!r} metric={rec.metric!r} action={rec.action[:150]!r} rationale={rec.rationale[:200]!r} expected_impact={rec.expected_impact[:150]!r} conf={rec.confidence}")
    lines.append(f"FORECASTS ({len(dash.forecasts)}):")
    for fc in dash.forecasts:
        lines.append(f"  - metric={fc.metric!r} conf={fc.confidence} quality_label={fc.quality_label!r} horizon={fc.horizon} has_scenarios={fc.has_scenarios}")
    lines.append(f"CONFIDENCE: score={dash.confidence.score} label={dash.confidence.label!r} factors={dash.confidence.factors} reasons={list(dash.confidence.reasons)[:2]}")
    out.append("\n".join(lines))

with open("/app/golden_dump.txt", "w", encoding="utf-8") as fh:
    fh.write("\n\n".join(out))
print("wrote", len(out), "entries")
