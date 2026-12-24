import json
from collections import Counter
from analytics_evaluation.dashboard_loader import scan_registry, classify_domain
from analytics_evaluation.dashboard_parser import parse_dashboard

files = scan_registry()
print("total files:", len(files))

# 1. duplicate dashboardId
ids = Counter()
for f in files:
    did = f.schema.get("dashboardId")
    ids[did] += 1
dupes = {k: v for k, v in ids.items() if v > 1 and k}
print("\n== duplicate dashboardId values ==")
for k, v in dupes.items():
    print(" ", k, "x", v)

# 2. missing decisionLayer
missing_dl = [f.file_name for f in files if not f.schema.get("decisionLayer")]
print("\n== missing/empty decisionLayer ==", len(missing_dl), "/", len(files))

# 3. missing headline
missing_headline = [f.file_name for f in files if not f.schema.get("headline")]
print("== missing/blank headline ==", len(missing_headline), "/", len(files))

# 4. no widgets/kpis at all (possibly corrupted/incomplete)
no_widgets = [f.file_name for f in files if not f.schema.get("widgets")]
print("== no widgets at all ==", len(no_widgets), "/", len(files))

# 5. schema version field presence
no_version = [f.file_name for f in files if "schemaVersion" not in f.schema and "version" not in f.schema]
print("== no schemaVersion/version field ==", len(no_version), "/", len(files))

# 6. content-identical dashboards (same headline + same KPI set — possible true duplicates, not just ID collision)
content_key = Counter()
for f in files:
    kpis = tuple(sorted(str(w.get("metric")) for w in (f.schema.get("widgets") or []) if isinstance(w, dict) and w.get("type") == "kpi"))
    key = (f.schema.get("headline"), kpis)
    content_key[key] += 1
content_dupes = {k: v for k, v in content_key.items() if v > 1 and k[0]}
print("\n== dashboards with IDENTICAL headline+KPI-set content (possible true content duplicates) ==")
for k, v in sorted(content_dupes.items(), key=lambda kv: -kv[1])[:15]:
    print(" ", v, "x  headline=", repr(k[0])[:60], " kpis=", k[1][:4])

# 7. classify domain distribution + which have NO dashboardId at all
no_id = [f.file_name for f in files if not f.schema.get("dashboardId")]
print("\n== files with no dashboardId at all ==", len(no_id))
print(no_id[:10])
