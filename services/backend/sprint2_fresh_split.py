import asyncio, json
from analytics_evaluation.dashboard_loader import scan_registry
from analytics_evaluation.dashboard_parser import load_parsed_dashboards
from analytics_evaluation.scorecard import score_all
from analytics_evaluation.benchmark import compute_benchmark

FRESH_FILES = frozenset({
    "sem-chinook-2f3dbf-medium.json",
    "sem-crm-data-b9de55-medium.json",
    "sem-hpcl-finance-dat-719890-medium.json",
    "sem-hpcl-lpg-data-196030-medium.json",
    "sem-hpcl-pipeline-da-7e86fd-medium.json",
    "sem-hpcl-retail-data-700526-medium.json",
    "sem-hpcl-supply-chai-5056b2-medium.json",
    "sem-hr-data-423465-medium.json",
    "sem-logistics-data-47dd0e-medium.json",
    "sem-manufacturing-da-25852d-medium.json",
    "sem-marketing-data-5a3d4e-medium.json",
    "sem-northwind-90228e-medium.json",
    "sem-saas-data-d001ad-medium.json",
    "sem-superstore-20dc41-medium.json",
})

async def main():
    files = scan_registry()
    fresh_raw = [f for f in files if f.file_name in FRESH_FILES]
    legacy_raw = [f for f in files if f.file_name not in FRESH_FILES]
    assert len(fresh_raw) == 14, len(fresh_raw)

    fresh_dash = load_parsed_dashboards(fresh_raw, frozenset(FRESH_FILES))
    legacy_dash = load_parsed_dashboards(legacy_raw)
    fresh_scores = score_all(fresh_dash)
    legacy_scores = score_all(legacy_dash)

    print("=== FRESH CORPUS (14 canonical, Sprint 2 repaired engine) ===")
    print(json.dumps(compute_benchmark(fresh_dash, fresh_scores), indent=2, default=str))
    print("\n=== LEGACY CORPUS (everything else,", len(legacy_dash), "dashboards) ===")
    print(json.dumps(compute_benchmark(legacy_dash, legacy_scores), indent=2, default=str))

asyncio.run(main())
