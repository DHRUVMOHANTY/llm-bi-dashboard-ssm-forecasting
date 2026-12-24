import json, glob, os

root = "knowledge/organizations/generic"
core_root = "knowledge/core"

def load_concepts(path):
    try:
        data = json.loads(open(path, encoding="utf-8").read())
    except Exception:
        return []
    return data.get("concepts", [])

print(f"{'pack':<20}{'concepts':>10}{'measures':>10}{'avg_aliases':>13}{'thin(<2)':>10}")
packs = sorted(os.listdir(root))
totals = {"concepts":0,"measures":0,"alias_sum":0,"thin":0}
for p in packs:
    onto = os.path.join(root, p, "ontology.json")
    concepts = load_concepts(onto)
    measures = [c for c in concepts if c.get("entity_type")=="measure"]
    alias_counts = [len(c.get("aliases", [])) for c in concepts]
    avg = sum(alias_counts)/len(alias_counts) if alias_counts else 0
    thin = sum(1 for a in alias_counts if a < 2)
    print(f"{p:<20}{len(concepts):>10}{len(measures):>10}{avg:>13.1f}{thin:>10}")
    totals["concepts"] += len(concepts)
    totals["measures"] += len(measures)
    totals["alias_sum"] += sum(alias_counts)
    totals["thin"] += thin

print("\n--- core modules ---")
for m in sorted(os.listdir(core_root)):
    onto = os.path.join(core_root, m, "ontology.json")
    concepts = load_concepts(onto)
    alias_counts = [len(c.get("aliases", [])) for c in concepts]
    avg = sum(alias_counts)/len(alias_counts) if alias_counts else 0
    thin = sum(1 for a in alias_counts if a < 2)
    print(f"core/{m:<15}{len(concepts):>10}{'':>10}{avg:>13.1f}{thin:>10}")

print(f"\nTOTAL packs: concepts={totals['concepts']} avg_aliases={totals['alias_sum']/totals['concepts']:.2f} thin(<2 aliases)={totals['thin']}")
