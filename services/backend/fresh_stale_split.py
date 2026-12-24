import asyncio, json
from datetime import datetime, timezone
import analytics_evaluation as ae
from analytics_evaluation.benchmark import compute_benchmark

CUTOFF = datetime(2026, 7, 15, tzinfo=timezone.utc)  # anything regenerated at/after this = "fresh" (this week's sprints)

async def main():
    result = await ae.run_evaluation(fill_missing_domains=False)
    dashboards = result["dashboards"]
    scores = result["scores"]
    fresh_ids, stale_ids = set(), set()
    for d in dashboards:
        mtime = datetime.fromisoformat(d.generated_date)
        (fresh_ids if mtime >= CUTOFF else stale_ids).add(d.dashboard_id)

    fresh_dash = [d for d in dashboards if d.dashboard_id in fresh_ids]
    stale_dash = [d for d in dashboards if d.dashboard_id in stale_ids]
    fresh_scores = [s for s in scores if s.dashboard_id in fresh_ids]
    stale_scores = [s for s in scores if s.dashboard_id in stale_ids]

    print("fresh:", len(fresh_dash), "stale:", len(stale_dash))
    print("\n--- FRESH (regenerated this week) ---")
    print(json.dumps(compute_benchmark(fresh_dash, fresh_scores), indent=2, default=str))
    print("\n--- STALE (pre-existing corpus) ---")
    print(json.dumps(compute_benchmark(stale_dash, stale_scores), indent=2, default=str))

asyncio.run(main())
