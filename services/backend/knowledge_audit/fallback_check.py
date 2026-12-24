import json, asyncio, sys
sys.path.insert(0, "/app")

from qa_engine.run_all import FULL_DATASETS
from runtime_query_engine import default_engine
from enterprise_knowledge.context import narrative_adapter_enabled, narrative_adapter_for
from intelligence_layer import build_semantic_intelligence
from studio_session.orchestrator import _headline_from_ranking
from executive_metric_intelligence import classify_metric

async def main():
    # Phase A hardening — EKL_NARRATIVE_ADAPTER scoped to this script's own work, not left set
    # for the rest of the process (matters if this script is ever imported/run from a longer-lived
    # process instead of invoked as a standalone CLI script).
    with narrative_adapter_enabled():
        for name, cfg in FULL_DATASETS:
            try:
                eng = default_engine.get_bundle(cfg)
                model = eng.model
                columns = [m.name for m in model.all_measures()] + [d.name for d in model.all_dimensions()]
                tables = [e.name for e in model.entities]
                adapter = narrative_adapter_for(columns, tables=tables, org="generic", force_enabled=True)
                intel = await build_semantic_intelligence(cfg, adapter=adapter)
                metric = _headline_from_ranking(intel.ranking, intel.bundle, adapter=adapter) or "Revenue"
                profile = intel.ranking.profile(metric) if intel.ranking else None
                c = classify_metric(metric, profile, adapter)
                fallback = "no authored EKL KPI" in " ".join(c.reasons)
                print(f"{name:<15} metric={metric:<25} class={c.metric_class.value:<12} fallback={fallback}")
            except Exception as e:
                print(f"{name:<15} ERROR {type(e).__name__}: {e}")

asyncio.run(main())
